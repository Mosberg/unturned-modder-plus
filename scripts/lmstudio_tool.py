#!/usr/bin/env python3
"""
lmstudio_tool.py — local LLM + VLM (LM Studio) for the Unturned / U3-SDK workflow. Stdlib only.

  doctor        server reachable? which LLMs/VLMs exist, which are loaded, what to load
  models        list models (type llm/vlm/embeddings, state, context, capabilities); --json
  load/unload   load or unload a model through the `lms` CLI
  chat          ask a model; --stream tokens, --image files (switches to a VLM), --history FILE keeps a
                conversation across calls, --json-schema FILE for structured output
  vision        chat that requires images (screenshots, icons, renders); --json gives a fixed QA schema
  review        deterministic `u3_sdk_tool.py validate` first, then an LLM second opinion per .dat/.asset
  delegate      hand a mechanical task to Cline (headless, LM Studio provider) inside one folder; prints a
                short report (changed files, local tokens, summary) instead of the whole transcript
  digest        condense big files/logs into a short brief (regex prefilter, map-reduce over the context)
  savings       totals from the offload ledger (~/.unturned-modder/offload.jsonl, $UM_OFFLOAD_LEDGER)

Config (flags override env): LM_STUDIO_BASE_URL (http://localhost:1234), LM_API_TOKEN, LM_STUDIO_MODEL,
LM_STUDIO_VLM_MODEL, LM_STUDIO_TIMEOUT (300). LM Studio loads a named-but-unloaded model on first use (JIT).

Rules: model output is advisory; the validator and the running game are the authority. Never send game
binaries, decompiled code, saves or keys to a model.
"""
from __future__ import annotations

import argparse
import base64
import glob
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
MAX_IMAGE_BYTES = 20 * 1024 * 1024
THINK = re.compile(r"<think>.*?</think>\s*", re.S)

SYSTEM_PROMPT = (
    "You are an Unturned (Steam 304930) modding assistant for the SmartlyDressedGames U3-SDK, Unity 2022.3.62f3. "
    "Facts: in .dat/.asset files '{' and '[' go on the line after their key; values with '//' must be quoted; "
    "GUIDs are 32 hex chars; mod IDs are >= 2000; prefer v2 Blueprints and current property names; MasterBundle.dat "
    "uses Asset_Bundle_Version 6; a folder's asset file is <Folder>/<Folder>.dat. Be concise and concrete. "
    "Never help bypass BattlEye or other anti-cheat, or build multiplayer cheats."
)

VISION_QA_SCHEMA = {
    "type": "object",
    "properties": {
        "subject_visible": {"type": "boolean"},
        "summary": {"type": "string"},
        "issues": {"type": "array", "items": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["missing", "invisible", "black_or_untextured", "wrong_colour",
                                                "washed_out", "too_dark", "clipping", "wrong_scale",
                                                "wrong_orientation", "floating_or_sunk", "ui", "other"]},
            "detail": {"type": "string"}}, "required": ["kind", "detail"]}},
    },
    "required": ["subject_visible", "summary", "issues"],
}


# Measured on an RTX 3070 8 GB + Ryzen 5 3600 + 32 GB (see skills/lmstudio/SKILL.md). Loaded models still win;
# override with LM_STUDIO_MODEL / LM_STUDIO_VLM_MODEL or --model.
PREFERRED = {
    "llm": ["qwen/qwen3.5-9b", "qwen/qwen3.6-35b-a3b", "qwen3.5-4b", "google/gemma-4-e4b"],
    "vlm": ["qwen/qwen3.5-9b", "qwen3.5-4b", "qwen/qwen3.6-35b-a3b", "google/gemma-4-e4b"],
}


class LMError(RuntimeError):
    pass


class LMStudio:
    def __init__(self, base_url: str | None = None, token: str | None = None, timeout: int | None = None):
        self.base = (base_url or os.environ.get("LM_STUDIO_BASE_URL") or "http://localhost:1234").rstrip("/")
        if self.base.endswith("/v1"):
            self.base = self.base[:-3]
        if "://" not in self.base:
            self.base = "http://" + self.base
        self.token = token or os.environ.get("LM_API_TOKEN") or "lm-studio"
        self.timeout = int(timeout or os.environ.get("LM_STUDIO_TIMEOUT", "300"))

    # ------------------------------------------------------------------ http
    def _req(self, method: str, path: str, payload: dict | None = None):
        data = json.dumps(payload).encode() if payload is not None else None
        return urllib.request.Request(self.base + path, data=data, method=method, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {self.token}"})

    def request(self, method: str, path: str, payload: dict | None = None) -> dict:
        try:
            with urllib.request.urlopen(self._req(method, path, payload), timeout=self.timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raise LMError(f"HTTP {e.code} on {path}: {e.read().decode(errors='replace')[:500]}") from e
        except urllib.error.URLError as e:
            raise LMError(f"Cannot reach LM Studio at {self.base} ({e.reason}). Start it: lms server start") from e

    def stream(self, path: str, payload: dict):
        """Yield parsed SSE JSON events from an OpenAI-compatible streaming endpoint."""
        try:
            with urllib.request.urlopen(self._req("POST", path, payload), timeout=self.timeout) as r:
                for raw in r:
                    line = raw.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    body = line[5:].strip()
                    if body == "[DONE]":
                        return
                    try:
                        yield json.loads(body)
                    except json.JSONDecodeError:
                        continue
        except urllib.error.HTTPError as e:
            raise LMError(f"HTTP {e.code} on {path}: {e.read().decode(errors='replace')[:500]}") from e
        except urllib.error.URLError as e:
            raise LMError(f"Cannot reach LM Studio at {self.base} ({e.reason}). Start it: lms server start") from e

    # ------------------------------------------------------------------ models
    def models(self) -> list[dict]:
        """Native /api/v0/models has type (llm/vlm/embeddings), state and capabilities; /v1/models does not."""
        try:
            return self.request("GET", "/api/v0/models").get("data", [])
        except LMError:
            return [{"id": m["id"], "type": "llm", "state": "unknown"}
                    for m in self.request("GET", "/v1/models").get("data", [])]

    def pick(self, kind: str, requested: str | None = None) -> str:
        """kind 'vlm' needs vision; 'llm' takes any chat model. Loaded models win; else JIT-load one."""
        env = os.environ.get("LM_STUDIO_VLM_MODEL" if kind == "vlm" else "LM_STUDIO_MODEL")
        if requested or env:
            return requested or env  # type: ignore[return-value]
        ms = self.models()
        ok = (lambda m: m.get("type") == "vlm") if kind == "vlm" else (lambda m: m.get("type") in ("llm", "vlm"))
        cands = [m for m in ms if ok(m)]
        if not cands:
            raise LMError(f"No {kind.upper()} available. Download one: lms get <model> (vision: a VLM such as qwen3.5)")
        pref = PREFERRED.get(kind, [])
        rank = lambda m: pref.index(m["id"]) if m["id"] in pref else len(pref)
        cands.sort(key=lambda m: (m.get("state") != "loaded", rank(m), m.get("type") != kind))
        return cands[0]["id"]


# ---------------------------------------------------------------------- message building
def image_part(path: str) -> dict:
    p = Path(path).expanduser()
    if p.suffix.lower() not in IMAGE_EXTS or not p.is_file():
        raise LMError(f"Not a supported image file ({', '.join(sorted(IMAGE_EXTS))}): {path}")
    if p.stat().st_size > MAX_IMAGE_BYTES:
        raise LMError(f"Image too large ({p.stat().st_size // 1024 // 1024} MB): {path}; downscale it first "
                      "(e.g. um win shot --scale 0.5)")
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"}}


def expand_images(items: list[str] | None) -> list[str]:
    out: list[str] = []
    for it in items or []:
        hits = sorted(glob.glob(it)) if any(c in it for c in "*?[") else [it]
        out.extend(h for h in hits if Path(h).suffix.lower() in IMAGE_EXTS)
    return out


def user_message(prompt: str, images: list[str]) -> dict:
    if not images:
        return {"role": "user", "content": prompt}
    return {"role": "user", "content": [{"type": "text", "text": prompt}, *map(image_part, images)]}


def load_history(path: str | None, system: str) -> list[dict]:
    if path and Path(path).exists():
        msgs = json.loads(Path(path).read_text(encoding="utf-8"))
        if msgs and msgs[0].get("role") == "system":
            return msgs
        return [{"role": "system", "content": system}, *msgs]
    return [{"role": "system", "content": system}]


def save_history(path: str | None, msgs: list[dict]) -> None:
    if not path:
        return
    # Images are stored as a placeholder so history files stay small and don't carry screenshots around.
    slim = []
    for m in msgs:
        if isinstance(m.get("content"), list):
            parts = [c if c.get("type") == "text" else {"type": "text", "text": "[image omitted]"} for c in m["content"]]
            slim.append({**m, "content": parts})
        else:
            slim.append(m)
    Path(path).write_text(json.dumps(slim, indent=1, ensure_ascii=False), encoding="utf-8")


def request_params(lm: "LMStudio", model: str, profile: str, think: bool | None = None,
                   temperature: float | None = None) -> dict:
    """Per-request sampling for a model family + task profile (same table as `tune`/presets).
    LM Studio honours `reasoning_effort` ("none" turns thinking off) but ignores chat_template_kwargs."""
    arch = next((m.get("arch") for m in lm.models() if m.get("id") == model), None)
    s = SAMPLING.get(family(arch), SAMPLING["default"]).get(profile) or SAMPLING["default"][profile]
    p = {"temperature": s["temp"] if temperature is None else temperature, "top_p": s["top_p"],
         "top_k": s["top_k"], "min_p": s["min_p"], "repeat_penalty": 1.0, "presence_penalty": s["presence"]}
    want = s["think"] if think is None else think
    if want is not None and family(arch) != "default":
        p["reasoning_effort"] = "medium" if want else "none"
    if want:
        p["max_tokens"] = THINK_MAX_TOKENS  # guard against reasoning loops; --max-tokens overrides
    return p


THINK_MAX_TOKENS = 12000


def complete(lm: LMStudio, model: str, messages: list[dict], *, stream: bool = False, temperature: float = 0.2,
             max_tokens: int | None = None, schema: dict | None = None, show_thinking: bool = False,
             out=sys.stdout, params: dict | None = None) -> str:
    body: dict = {"model": model, "messages": messages, "temperature": temperature, "stream": stream}
    if params:
        body.update(params)
    if max_tokens:
        body["max_tokens"] = max_tokens
    if schema:
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "result", "strict": True, "schema": schema}}
    if not stream:
        r = lm.request("POST", "/v1/chat/completions", body)
        choice = r["choices"][0]
        text = choice["message"].get("content") or ""
        if not text.strip() and choice.get("finish_reason") == "length":
            used = (r.get("usage") or {}).get("completion_tokens_details", {}).get("reasoning_tokens")
            raise LMError(f"model hit max_tokens before answering (reasoning tokens: {used}); raise --max-tokens "
                          "or drop it")
        return text if show_thinking else THINK.sub("", text).strip()
    # Streaming: print tokens as they arrive; hide <think> / reasoning_content unless asked.
    pieces: list[str] = []
    in_think = False
    thought = 0
    finish = None
    for ev in lm.stream("/v1/chat/completions", body):
        ch = (ev.get("choices") or [{}])[0]
        finish = ch.get("finish_reason") or finish
        delta = ch.get("delta", {})
        if delta.get("reasoning_content"):
            thought += 1
            if show_thinking:
                out.write(delta["reasoning_content"])
                out.flush()
            elif thought % 100 == 0:
                print(f"\r[thinking... {thought} tokens]", end="", file=sys.stderr, flush=True)
        tok = delta.get("content") or ""
        if not tok:
            continue
        pieces.append(tok)
        if "<think>" in tok:
            in_think = True
        if not in_think or show_thinking:
            out.write(tok)
            out.flush()
        if "</think>" in tok:
            in_think = False
    out.write("\n")
    if thought and not show_thinking:
        print(f"\r[thought for {thought} tokens]   ", file=sys.stderr)
    text = "".join(pieces)
    if not text.strip() and finish == "length":
        raise LMError(f"model hit max_tokens while thinking ({thought} reasoning tokens); use --no-think, a bigger "
                      "model, or raise --max-tokens")
    return text if show_thinking else THINK.sub("", text).strip()


# ---------------------------------------------------------------------- commands
def cmd_doctor(lm: LMStudio, a) -> int:
    try:
        ms = lm.models()
    except LMError as e:
        print(f"[FAIL] {e}")
        return 1
    print(f"[ OK ] LM Studio at {lm.base}: {len(ms)} model(s)")
    for m in ms:
        print(f"       {m.get('type', '?'):10} {m.get('state', '?'):11} {m['id']}  {','.join(m.get('capabilities', []))}")
    llm = [m for m in ms if m.get("type") in ("llm", "vlm")]
    vlm = [m for m in ms if m.get("type") == "vlm"]
    loaded = [m["id"] for m in ms if m.get("state") == "loaded"]
    print(f"[{' OK ' if llm else 'FAIL'}] chat model available" + (f" (e.g. {llm[0]['id']})" if llm else ""))
    print(f"[{' OK ' if vlm else 'WARN'}] vision model available" + (f" (e.g. {vlm[0]['id']})" if vlm else
                                                                     " -> needed for screenshots: lms get <vlm>"))
    print(f"[INFO] loaded: {', '.join(loaded) or 'none (first request JIT-loads; or: lms load <id>)'}")
    print(f"[INFO] lms CLI: {shutil.which('lms') or 'not on PATH'}")
    return 0 if llm else 1


def cmd_models(lm: LMStudio, a) -> int:
    ms = lm.models()
    if a.json:
        print(json.dumps(ms, indent=2))
    else:
        for m in ms:
            if a.type and m.get("type") != a.type:
                continue
            print(f"{m.get('type', '?'):10} {m.get('state', '?'):11} {m.get('max_context_length', ''):>7} {m['id']}")
    return 0


def cmd_load(lm: LMStudio, a) -> int:
    lms = shutil.which("lms")
    if not lms:
        print("[FAIL] `lms` not on PATH (LM Studio > Developer > install CLI).")
        return 1
    cmd = [lms, "unload", a.model] if a.unload else [lms, "load", a.model, "-y"]
    if not a.unload and a.context:
        cmd += ["--context-length", str(a.context)]
    if a.unload and a.model == "--all":
        cmd = [lms, "unload", "--all"]
    return subprocess.call(cmd)


def _read_prompt(a) -> str:
    if a.prompt == "-" or (not a.prompt and not sys.stdin.isatty()):
        return sys.stdin.read()
    if not a.prompt:
        raise LMError("No prompt given.")
    return a.prompt


def cmd_chat(lm: LMStudio, a, require_images: bool = False) -> int:
    images = expand_images(a.image)
    if require_images and not images:
        raise LMError("vision needs at least one --image")
    model = lm.pick("vlm" if images else "llm", a.model)
    system = Path(a.system_file).read_text(encoding="utf-8") if a.system_file else (a.system or SYSTEM_PROMPT)
    msgs = load_history(a.history, system)
    prompt = _read_prompt(a)
    if a.file:
        for f in a.file:
            prompt += f"\n\n--- {f} ---\n```\n{Path(f).read_text(encoding='utf-8', errors='replace')[:a.max_chars]}\n```"
    msgs.append(user_message(prompt, images))
    schema = None
    if getattr(a, "json", False):
        schema = VISION_QA_SCHEMA
    if a.json_schema:
        schema = json.loads(Path(a.json_schema).read_text(encoding="utf-8"))
    t0 = time.time()
    if not a.quiet:
        print(f"[model {model}{' + ' + str(len(images)) + ' image(s)' if images else ''}, profile "
              f"{a.profile or ('vision' if images else 'coding')}]", file=sys.stderr)
    profile = a.profile or ("vision" if images else "coding")
    params = request_params(lm, model, profile, a.think, a.temperature)
    text = complete(lm, model, msgs, stream=a.stream and not schema, max_tokens=a.max_tokens, schema=schema,
                    show_thinking=a.show_thinking, params=params)
    if not (a.stream and not schema):
        print(text)
    msgs.append({"role": "assistant", "content": text})
    save_history(a.history, msgs)
    if not a.quiet:
        print(f"[{time.time() - t0:.1f}s]", file=sys.stderr)
    if schema:
        try:
            json.loads(text)
        except json.JSONDecodeError:
            print("[WARN] model did not return valid JSON", file=sys.stderr)
            return 1
    return 0


def cmd_review(lm: LMStudio, a) -> int:
    root = Path(a.dir)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import u3_sdk_tool as u3  # deterministic validator first

    issues, stats = u3.validate_tree(root)
    by_file: dict[str, list] = {}
    for i in issues:
        by_file.setdefault(i.path, []).append(i)
    errs = sum(i.severity == "error" for i in issues)
    print(f"Validator: {stats['dat_files']} files, {errs} error(s), {len(issues) - errs} other finding(s).")
    files = [f for f in u3.iter_asset_files(root) if not u3.is_localization(f)]
    if a.only_flagged:
        files = [f for f in files if str(f) in by_file]
    files = files[: a.limit]
    if not files:
        print("Nothing to review.")
        return 0 if not errs else 1
    model = lm.pick("llm", a.model)
    for f in files:
        found = "\n".join(f"- {i}" for i in by_file.get(str(f), [])) or "- none"
        prompt = (f"Review this Unturned asset definition `{f.name}` (folder `{f.parent.name}`). The deterministic "
                  f"validator reported:\n{found}\n\nList only concrete problems the validator did not catch "
                  "(wrong or misspelled keys for this Type, implausible values, missing properties that this Type "
                  "needs) and give corrected lines. Say 'No further issues.' if there are none.\n\n```\n"
                  + u3.read_text(f)[: a.max_chars] + "\n```")
        print(f"\n=== {f} ===")
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]
        text = complete(lm, model, msgs, stream=a.stream, max_tokens=a.max_tokens,
                        params=request_params(lm, model, "coding"))
        if not a.stream:
            print(text)
    return 1 if errs else 0


# ---------------------------------------------------------------------- tuning (LM Studio per-model defaults)
# Sampling per model family and task, from the vendors' published recommendations:
# - Qwen 3.5/3.6 (Qwen/Unsloth model cards): thinking+coding 0.6/0.95/20, presence 0; thinking general 1.0/0.95/20,
#   presence 1.5; non-thinking 0.7/0.8/20, presence 1.5; repetition penalty 1.0 (off). Don't use greedy/very low
#   temperature with thinking: it loops.
# - Gemma 3/4 (Google): temperature 1.0, top_k 64, top_p 0.95, min_p 0.
# llama.cpp's default repeat penalty 1.1 punishes the brackets/indentation code repeats on purpose, so it's off.
SAMPLING = {
    "qwen35": {
        "coding":   dict(think=True, temp=0.6, top_p=0.95, top_k=20, min_p=0.0, presence=0.0),
        "general":  dict(think=True, temp=1.0, top_p=0.95, top_k=20, min_p=0.0, presence=1.5),
        "vision":   dict(think=False, temp=0.7, top_p=0.8, top_k=20, min_p=0.0, presence=1.5),
        "fast":     dict(think=False, temp=0.7, top_p=0.8, top_k=20, min_p=0.0, presence=1.5),
        "creative": dict(think=False, temp=1.0, top_p=0.95, top_k=20, min_p=0.0, presence=1.5),
    },
    "gemma4": {p: dict(think=p in ("coding", "general"), temp=1.0, top_p=0.95, top_k=64, min_p=0.0, presence=0.0)
               for p in ("coding", "general", "vision", "fast", "creative")},
    "default": {
        "coding":   dict(think=None, temp=0.2, top_p=0.95, top_k=40, min_p=0.05, presence=0.0),
        "general":  dict(think=None, temp=0.5, top_p=0.95, top_k=40, min_p=0.05, presence=0.0),
        "vision":   dict(think=None, temp=0.2, top_p=0.9, top_k=40, min_p=0.05, presence=0.0),
        "fast":     dict(think=None, temp=0.3, top_p=0.95, top_k=40, min_p=0.05, presence=0.0),
        "creative": dict(think=None, temp=0.9, top_p=0.95, top_k=50, min_p=0.05, presence=0.0),
    },
}


def family(arch: str | None) -> str:
    a = (arch or "").lower()
    if a.startswith("qwen3"):
        return "qwen35"
    if a.startswith("gemma"):
        return "gemma4"
    return "default"


def sampling_fields(fam: str, profile: str, budget: int | None = None) -> list[dict]:
    s = SAMPLING.get(fam, SAMPLING["default"]).get(profile) or SAMPLING["default"][profile]
    f = [
        {"key": "llm.prediction.temperature", "value": s["temp"]},
        {"key": "llm.prediction.topPSampling", "value": {"checked": True, "value": s["top_p"]}},
        {"key": "llm.prediction.topKSampling", "value": s["top_k"]},
        {"key": "llm.prediction.minPSampling", "value": {"checked": s["min_p"] > 0, "value": s["min_p"]}},
        {"key": "llm.prediction.repeatPenalty", "value": {"checked": False, "value": 1.0}},
        {"key": "llm.prediction.llama.presencePenalty", "value": {"checked": s["presence"] > 0, "value": s["presence"]}},
        {"key": "llm.prediction.contextOverflowPolicy", "value": "truncateMiddle"},
    ]
    if s["think"] is not None:
        f.append({"key": "llm.prediction.reasoning.enableThinking", "value": s["think"]})
        # Small thinking models can reason in circles until the context is full; a budget ends that.
        if budget:
            f.append({"key": "llm.prediction.reasoning.budgetTokens", "value": {"checked": True, "value": budget}})
    return f


def load_fields(size_gb: float, moe: bool, context: int, threads: int, gpu: str, moe_cpu: str | None,
                kv: str, moe_cache: int | None = None) -> list[dict]:
    f = [
        {"key": "llm.load.contextLength", "value": context},
        {"key": "llm.load.llama.acceleration.offloadRatio", "value": gpu},
        {"key": "llm.load.llama.flashAttention", "value": True},
        {"key": "llm.load.llama.kCacheQuantizationType", "value": {"checked": kv != "f16", "value": kv}},
        {"key": "llm.load.llama.vCacheQuantizationType", "value": {"checked": kv != "f16", "value": kv}},
        {"key": "llm.load.llama.cpuThreadPoolSize", "value": threads},
        {"key": "llm.load.llama.tryMmap", "value": True},
    ]
    if moe:
        f.append({"key": "llm.load.numCpuExpertLayersRatio", "value": moe_cpu or "max"})
        if moe_cache is not None:
            f.append({"key": "llm.load.moeCacheMiB", "value": moe_cache})
    return f


def merge_fields(old: list[dict], new: list[dict]) -> list[dict]:
    keys = {n["key"] for n in new}
    return [o for o in old if o.get("key") not in keys] + new


def lms_models() -> list[dict]:
    lms = shutil.which("lms")
    if not lms:
        raise LMError("`lms` not on PATH")
    out = subprocess.run([lms, "ls", "--json"], capture_output=True, text=True, encoding="utf-8")
    return json.loads(out.stdout or "[]")


def physical_cores() -> int:
    try:
        if sys.platform == "win32":
            out = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  "(Get-CimInstance Win32_Processor | Measure-Object NumberOfCores -Sum).Sum"],
                                 capture_output=True, text=True, timeout=30).stdout.strip()
            return max(1, int(out))
    except Exception:
        pass
    return max(1, (os.cpu_count() or 2) // 2)


def cmd_tune(lm: LMStudio, a) -> int:
    """Write best-practice Load + Inference defaults into LM Studio's per-model config (what the Load and
    Inference tabs show). Existing fields such as mmproj argument overrides are kept. Re-load the model after."""
    root = Path(a.lmstudio_home or Path.home() / ".lmstudio") / ".internal" / "user-concrete-model-default-config"
    ms = {m["modelKey"]: m for m in lms_models()}
    if a.model not in ms:
        raise LMError(f"unknown model key {a.model!r}; see `lms ls`")
    m = ms[a.model]
    size_gb = (m.get("sizeBytes") or 0) / 1e9
    moe = bool(re.search(r"-a\d+(\.\d+)?b", a.model.lower()) or "moe" in (m.get("architecture") or "").lower())
    vram = a.vram_gb
    if a.context:
        ctx = a.context
    elif moe:
        ctx = 32768
    else:
        ctx = 32768 if size_gb < vram * 0.6 else 16384 if size_gb < vram * 0.9 else 8192
    threads = a.threads or physical_cores()
    fam = family(m.get("architecture"))
    path = root / (m["path"] + ".json")
    cfg = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"preset": "", "operation": {"fields": []},
                                                                                "load": {"fields": []}}
    cfg.setdefault("operation", {"fields": []})
    cfg.setdefault("load", {"fields": []})
    budget = a.reasoning_budget if a.reasoning_budget is not None else (4096 if size_gb < 5 else 8192)
    cfg["operation"]["fields"] = merge_fields(cfg["operation"].get("fields", []),
                                              sampling_fields(fam, a.profile, budget or None))
    cfg["load"]["fields"] = merge_fields(cfg["load"].get("fields", []),
                                         load_fields(size_gb, moe, ctx, threads, a.gpu, a.moe_cpu, a.kv, a.moe_cache))
    print(f"{a.model}: family {fam}, profile {a.profile}, {size_gb:.1f} GB, {'MoE, ' if moe else ''}context {ctx}, "
          f"threads {threads}, KV {a.kv}, gpu {a.gpu}" + (f", MoE experts on CPU: {a.moe_cpu or 'max'}" if moe else ""))
    if a.dry_run:
        print(json.dumps(cfg, indent=2))
        return 0
    if path.exists():
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    print(f"[OK] wrote {path} (backup .bak). Reload the model (lms unload {a.model}) for load settings to apply.")
    return 0


PRESET_PROFILES = {"coding": "UM Coding (thinking)", "general": "UM General (thinking)",
                   "vision": "UM Vision / Screenshot QA", "fast": "UM Fast (no thinking)",
                   "creative": "UM Creative"}


def cmd_presets(lm: LMStudio, a) -> int:
    """Write Inference presets (Preset dropdown) for one model family."""
    root = Path(a.lmstudio_home or Path.home() / ".lmstudio") / "config-presets"
    root.mkdir(parents=True, exist_ok=True)
    for prof, name in PRESET_PROFILES.items():
        full = f"{name} — {a.family}"
        ident = "@local:um-" + re.sub(r"[^a-z0-9]+", "-", f"{prof}-{a.family}".lower()).strip("-")
        fields = sampling_fields(a.family, prof, 8192)
        if prof == "vision":
            fields.append({"key": "llm.prediction.systemPrompt", "value":
                           "You QA screenshots and renders from game mods. Describe only what is visible. If unsure, "
                           "say so. Never invent problems."})
        preset = {"identifier": ident, "name": full, "changed": True, "operation": {"fields": fields},
                  "load": {"fields": []}}
        p = root / (ident.split(":", 1)[1] + ".preset.json")
        p.write_text(json.dumps(preset, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[OK] {p.name}: {full}")
    return 0


BENCH_PROMPT = ("Write a Python function `parse_dat(text)` that parses Unturned .dat text into a dict: one "
                "'Key Value' pair per line, '//' line comments ignored, and '{'/'[' blocks on their own lines "
                "parsed recursively into dicts/lists. Include a short docstring.")


def cmd_bench(lm: LMStudio, a) -> int:
    """Load each model with the given settings, time a fixed prompt via /api/v0 stats, unload. Real numbers
    for *this* machine beat any model-card estimate."""
    lms = shutil.which("lms")
    rows = []
    for model in a.models:
        if lms and not a.no_load:
            subprocess.call([lms, "unload", "--all"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            cmd = [lms, "load", model, "-y", "--context-length", str(a.context), "--identifier", "bench"]
            if a.gpu:
                cmd += ["--gpu", a.gpu]
            t0 = time.time()
            if subprocess.call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) != 0:
                rows.append({"model": model, "error": "load failed (too big for RAM/VRAM at this context?)"})
                continue
            load_s = time.time() - t0
            target = "bench"
        else:
            load_s, target = 0.0, model
        runs = []
        for _ in range(a.runs):
            body = {"model": target, "messages": [{"role": "user", "content": a.prompt or BENCH_PROMPT}],
                    "max_tokens": a.max_tokens, "temperature": 0.6, "stream": False}
            if a.no_think:
                body["chat_template_kwargs"] = {"enable_thinking": False}
            try:
                r = lm.request("POST", "/api/v0/chat/completions", body)
            except LMError as e:
                runs.append({"error": str(e)[:120]})
                continue
            st = r.get("stats", {})
            runs.append({"tps": st.get("tokens_per_second"), "ttft": st.get("time_to_first_token"),
                         "tokens": (r.get("usage") or {}).get("completion_tokens")})
        ok = [x for x in runs if x.get("tps")]
        rows.append({"model": model, "load_s": round(load_s, 1),
                     "tok_s": round(sum(x["tps"] for x in ok) / len(ok), 1) if ok else None,
                     "ttft_s": round(sum(x["ttft"] for x in ok) / len(ok), 2) if ok else None,
                     "tokens": ok[-1]["tokens"] if ok else None,
                     "error": None if ok else (runs[-1].get("error") if runs else "no runs")})
        if lms and not a.no_load:
            subprocess.call([lms, "unload", "bench"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if a.json:
        print(json.dumps(rows, indent=2))
    else:
        print(f"context {a.context}, gpu {a.gpu or 'auto'}, max_tokens {a.max_tokens}, runs {a.runs}")
        print(f"{'model':55} {'tok/s':>7} {'ttft s':>7} {'load s':>7}")
        for r in rows:
            if r.get("error"):
                print(f"{r['model']:55} ERROR {r['error']}")
            else:
                print(f"{r['model']:55} {r['tok_s']:>7} {r['ttft_s']:>7} {r['load_s']:>7}")
    return 0 if all(not r.get("error") for r in rows) else 1


# ---------------------------------------------------------------------- offload (Claude Code -> local model)
# Claude Code hands mechanical, token-heavy work to the local model and reads only a short result:
#   delegate  a whole task to Cline (headless, LM Studio provider) inside one folder
#   digest    a big file (log, doc, generated output) -> a short brief, map-reduce over the 32K context
#   savings   what the ledger says was processed locally instead of in the cloud context
# The local result is a draft: the caller checks the diff, runs the tests/validator/game. Nothing is trusted
# because the model said "verified".

DELEGATE_RULES = (
    "Rules for this task: work only inside the current working directory; do not open, launch or modify the game, "
    "Steam, BattlEye, saves or anything outside this folder; do not commit, push, publish or install packages; do "
    "not delete files you did not create. Keep changes minimal and in the existing style. When done, reply with a "
    "short summary: every file you changed or created, the command you ran to check it and its result, and "
    "anything you could not do."
)
CLINE_DATA = Path.home() / ".cline" / "unturned-modder"  # isolated from the VS Code extension's ~/.cline/data


def ledger_path() -> Path:
    return Path(os.environ.get("UM_OFFLOAD_LEDGER") or Path.home() / ".unturned-modder" / "offload.jsonl")


def ledger_add(entry: dict) -> None:
    try:
        p = ledger_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **entry}
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def git_changes(cwd: Path) -> set[str] | None:
    """Paths git reports as changed/untracked (None when cwd is not in a git work tree)."""
    try:
        r = subprocess.run(["git", "-C", str(cwd), "status", "--porcelain", "--untracked-files=all"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    return {line[3:].strip().strip('"') for line in r.stdout.splitlines() if len(line) > 3}


PATH_KEYS = ("path", "file_path", "filePath", "file", "target_file", "paths", "files")


def parse_cline_events(lines) -> dict:
    """Fold Cline's --json event stream into a small report (final text, usage, tools, touched paths)."""
    rep = {"finish": None, "text": "", "usage": {}, "tools": {}, "paths": [], "errors": [], "iterations": 0}
    for raw in lines:
        raw = raw.strip()
        if not raw.startswith("{"):
            continue
        try:
            ev = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "run_result":
            rep["finish"] = ev.get("finishReason")
            rep["text"] = ev.get("text") or rep["text"]
            rep["usage"] = ev.get("aggregateUsage") or ev.get("usage") or {}
            rep["iterations"] = ev.get("iterations", 0)
            rep["model"] = (ev.get("model") or {}).get("id")
            rep["duration_ms"] = ev.get("durationMs")
            continue
        e = ev.get("event") or {}
        if ev.get("type") == "error" or e.get("type") == "error":
            rep["errors"].append(str(ev.get("message") or e.get("message") or e.get("error") or ev)[:300])
        if e.get("type") == "content_start" and e.get("contentType") == "tool":
            name = e.get("toolName") or "?"
            rep["tools"][name] = rep["tools"].get(name, 0) + 1
            inp = e.get("input") or {}
            for k in PATH_KEYS:
                v = inp.get(k) if isinstance(inp, dict) else None
                for p in (v if isinstance(v, list) else [v]):
                    if isinstance(p, str) and p and p not in rep["paths"]:
                        rep["paths"].append(p)
        if e.get("type") == "done" and not rep["text"]:
            rep["text"] = e.get("text") or ""
            rep["finish"] = rep["finish"] or e.get("reason")
    return rep


def cmd_delegate(lm: LMStudio, a) -> int:
    cline = shutil.which("cline")
    if not cline:
        raise LMError("Cline CLI not found: npm i -g cline")
    cwd = Path(a.cwd).resolve()
    if not cwd.is_dir():
        raise LMError(f"--cwd {cwd} is not a folder")
    task = _read_prompt(a)
    for f in a.file or []:
        task += f"\n\nRead this file first: {f}"
    model = lm.pick("llm", a.model)  # also proves the server is up before Cline starts
    data_dir = Path(a.data_dir) if a.data_dir else CLINE_DATA
    data_dir.mkdir(parents=True, exist_ok=True)
    before = git_changes(cwd)
    cmd = [cline, "-P", "lmstudio", "-m", model, "--data-dir", str(data_dir), "-c", str(cwd), "--json",
           "--thinking", a.thinking, "--retries", str(a.retries), "-t", str(a.max_seconds)]
    if a.plan:
        cmd.append("--plan")
    if a.worktree:
        cmd.append("--worktree")
    cmd.append(task + "\n\n" + (a.rules or DELEGATE_RULES))
    log_dir = data_dir / "runs"
    log_dir.mkdir(exist_ok=True)
    log = log_dir / time.strftime("%Y%m%d-%H%M%S.jsonl")
    t0 = time.time()
    env = dict(os.environ, LMSTUDIO_BASE_URL=lm.base)
    with log.open("w", encoding="utf-8") as out:
        try:
            p = subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT, timeout=a.max_seconds + 60,
                               env=env, stdin=subprocess.DEVNULL)
            code = p.returncode
        except subprocess.TimeoutExpired:
            code = 124
    rep = parse_cline_events(log.read_text(encoding="utf-8", errors="replace").splitlines())
    after = git_changes(cwd)
    changed = sorted(after - before) if before is not None and after is not None else None
    secs = round(time.time() - t0, 1)
    u = rep["usage"]
    ledger_add({"cmd": "delegate", "model": model, "cwd": str(cwd), "plan": a.plan, "seconds": secs,
                "finish": rep["finish"], "input_tokens": u.get("inputTokens", 0),
                "output_tokens": u.get("outputTokens", 0), "changed": len(changed or [])})
    ok = code == 0 and rep["finish"] == "completed"
    if a.json:
        print(json.dumps({**rep, "exit": code, "seconds": secs, "changed": changed, "log": str(log)}, indent=1))
    else:
        print(f"[{'DONE' if ok else 'FAIL'}] {model} in {secs}s, {rep['iterations']} turns, "
              f"{u.get('inputTokens', 0)} in / {u.get('outputTokens', 0)} out tokens (local)")
        if changed is not None:
            print("changed: " + (", ".join(changed) if changed else "(nothing)"))
        elif rep["paths"]:
            print("touched: " + ", ".join(rep["paths"][:30]))
        if rep["tools"]:
            print("tools: " + ", ".join(f"{k}x{v}" for k, v in sorted(rep["tools"].items())))
        for e in rep["errors"][:5]:
            print("error: " + e)
        print("summary: " + (rep["text"] or "(none)").strip()[: a.max_summary])
        print(f"log: {log}")
        print("next: review the diff and run the checks yourself; the local model's claims are not verification.")
    return 0 if ok else 1


def _chunks(text: str, size: int) -> list[str]:
    out, cur, n = [], [], 0
    for line in text.splitlines(keepends=True):
        if n + len(line) > size and cur:
            out.append("".join(cur)); cur, n = [], 0
        cur.append(line[:size]); n += min(len(line), size)
    if cur:
        out.append("".join(cur))
    return out


def prefilter(text: str, grep: str | None, context: int) -> str:
    """Keep only lines matching a regex (plus context) and collapse exact repeats, before the model sees them."""
    lines = text.splitlines()
    if grep:
        rx = re.compile(grep, re.I)
        keep = set()
        for i, l in enumerate(lines):
            if rx.search(l):
                keep.update(range(max(0, i - context), min(len(lines), i + context + 1)))
        lines = [lines[i] for i in sorted(keep)]
    out, last, rep = [], None, 0
    for l in lines:
        key = re.sub(r"^\[[^\]]*\]\s*", "", l)  # ignore timestamps when collapsing
        if key == last:
            rep += 1
            continue
        if rep:
            out.append(f"    (previous line repeated {rep} more times)")
        out.append(l); last, rep = key, 0
    if rep:
        out.append(f"    (previous line repeated {rep} more times)")
    return "\n".join(out)


def cmd_digest(lm: LMStudio, a) -> int:
    texts = []
    for f in a.files:
        p = Path(f)
        if not p.is_file():
            raise LMError(f"not a file: {f}")
        raw = p.read_text(encoding="utf-8", errors="replace")
        if a.tail:
            raw = "\n".join(raw.splitlines()[-a.tail:])
        texts.append(f"=== {p.name} ===\n" + prefilter(raw, a.grep, a.context))
    text = "\n".join(texts)
    model = lm.pick("llm", a.model)
    params = request_params(lm, model, "fast", think=False)
    focus = a.focus or "errors, warnings, exceptions and anything that explains a failure"
    sys_msg = ("You condense material for another engineer who will not read the original. Quote exact error "
               "lines, file names, IDs and numbers verbatim. Never invent facts that are not in the text.")
    chunks = _chunks(text, a.chunk_chars)
    notes, t0, tin, tout = [], time.time(), 0, 0
    for i, ch in enumerate(chunks):
        if a.verbose:
            print(f"[digest] chunk {i + 1}/{len(chunks)} ({len(ch)} chars)", file=sys.stderr)
        body = {"model": model, "messages": [
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": f"Focus: {focus}\nExtract the relevant facts from part {i + 1}/{len(chunks)} "
                                        f"as terse bullet points (or 'nothing relevant').\n\n{ch}"}],
            **params, "max_tokens": 1200}
        r = lm.request("POST", "/v1/chat/completions", body)
        notes.append(THINK.sub("", r["choices"][0]["message"].get("content") or "").strip())
        tin += (r.get("usage") or {}).get("prompt_tokens", 0); tout += (r.get("usage") or {}).get("completion_tokens", 0)
    final = notes[0] if len(notes) == 1 else None
    if final is None:
        body = {"model": model, "messages": [
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": f"Focus: {focus}\nMerge these notes into one brief of at most {a.lines} "
                                        "bullet points, most important first, duplicates removed.\n\n" +
                                        "\n\n".join(f"Part {i + 1}:\n{n}" for i, n in enumerate(notes))}],
            **params, "max_tokens": 1500}
        r = lm.request("POST", "/v1/chat/completions", body)
        final = THINK.sub("", r["choices"][0]["message"].get("content") or "").strip()
        tin += (r.get("usage") or {}).get("prompt_tokens", 0); tout += (r.get("usage") or {}).get("completion_tokens", 0)
    secs = round(time.time() - t0, 1)
    ledger_add({"cmd": "digest", "model": model, "files": a.files, "chars": len(text), "seconds": secs,
                "input_tokens": tin, "output_tokens": tout})
    print(final)
    print(f"\n[digest: {len(text)} chars in {len(chunks)} part(s) -> {len(final)} chars, {model}, {secs}s, local "
          f"tokens {tin} in / {tout} out. Verify quoted lines in the source before acting.]")
    return 0


def cmd_savings(lm: LMStudio, a) -> int:
    p = ledger_path()
    rows = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    if a.since:
        rows = [r for r in rows if r.get("ts", "") >= a.since]
    agg: dict = {}
    for r in rows:
        g = agg.setdefault(r.get("cmd", "?"), {"runs": 0, "input_tokens": 0, "output_tokens": 0, "seconds": 0.0})
        g["runs"] += 1
        g["input_tokens"] += int(r.get("input_tokens") or 0)
        g["output_tokens"] += int(r.get("output_tokens") or 0)
        g["seconds"] += float(r.get("seconds") or 0)
    if a.json:
        print(json.dumps({"ledger": str(p), "by_command": agg}, indent=1))
        return 0
    print(f"ledger: {p}")
    if not agg:
        print("no local runs recorded yet")
        return 0
    print(f"{'command':10} {'runs':>5} {'local in':>10} {'local out':>10} {'minutes':>8}")
    for k, g in sorted(agg.items()):
        print(f"{k:10} {g['runs']:>5} {g['input_tokens']:>10} {g['output_tokens']:>10} {g['seconds'] / 60:>8.1f}")
    tot = sum(g["input_tokens"] + g["output_tokens"] for g in agg.values())
    print(f"total tokens processed locally instead of in the cloud context: {tot}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="LM Studio LLM/VLM bridge for Unturned modding",
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument("--base-url", help="LM Studio server (default $LM_STUDIO_BASE_URL or http://localhost:1234)")
    p.add_argument("--token", help="API token if server auth is on (default $LM_API_TOKEN)")
    p.add_argument("--timeout", type=int)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    m = sub.add_parser("models")
    m.add_argument("--json", action="store_true")
    m.add_argument("--type", choices=["llm", "vlm", "embeddings"])
    m.set_defaults(fn=cmd_models)
    for name, unload in (("load", False), ("unload", True)):
        l = sub.add_parser(name)
        l.add_argument("model", help="model id (unload: --all for every model)")
        l.add_argument("--context", type=int, help="context length (load)")
        l.set_defaults(fn=cmd_load, unload=unload)

    def chat_args(c, vision: bool):
        c.add_argument("prompt", nargs="?", help="prompt text, or '-' / piped stdin")
        c.add_argument("--image", action="append", required=False, help="image path or glob (repeatable)")
        c.add_argument("--file", action="append", help="append a text file to the prompt (repeatable)")
        c.add_argument("--max-chars", type=int, default=12000)
        c.add_argument("--model")
        c.add_argument("--system")
        c.add_argument("--system-file")
        c.add_argument("--history", help="JSON file that keeps the conversation between calls")
        c.add_argument("--stream", action="store_true", help="print tokens as they arrive")
        c.add_argument("--show-thinking", action="store_true", help="keep <think> / reasoning output")
        c.add_argument("--temperature", type=float, help="override the profile's temperature")
        c.add_argument("--profile", choices=["coding", "general", "vision", "fast", "creative"],
                       help="sampling profile (default: vision with images, else coding)")
        c.add_argument("--think", dest="think", action="store_true", default=None, help="force thinking on")
        c.add_argument("--no-think", dest="think", action="store_false", help="force thinking off (faster)")
        c.add_argument("--max-tokens", type=int)
        c.add_argument("--json-schema", help="JSON Schema file for structured output")
        c.add_argument("--quiet", action="store_true")
        if vision:
            c.add_argument("--json", action="store_true", help="screenshot QA schema (visible/summary/issues)")

    c = sub.add_parser("chat")
    chat_args(c, False)
    c.set_defaults(fn=lambda lm, a: cmd_chat(lm, a))
    v = sub.add_parser("vision")
    chat_args(v, True)
    v.set_defaults(fn=lambda lm, a: cmd_chat(lm, a, require_images=True))
    r = sub.add_parser("review")
    r.add_argument("--dir", required=True)
    r.add_argument("--model")
    r.add_argument("--only-flagged", action="store_true", help="only files the validator flagged")
    r.add_argument("--limit", type=int, default=20)
    r.add_argument("--max-chars", type=int, default=12000)
    r.add_argument("--max-tokens", type=int, help="cap per file (thinking tokens count; default: none)")
    r.add_argument("--stream", action="store_true")
    r.set_defaults(fn=cmd_review)
    b = sub.add_parser("bench", help="measure tok/s and time-to-first-token per model on this machine")
    b.add_argument("models", nargs="+", help="model keys (lms ls)")
    b.add_argument("--context", type=int, default=16384)
    b.add_argument("--gpu", help="lms --gpu value: max | off | 0..1 (default: LM Studio auto)")
    b.add_argument("--max-tokens", type=int, default=384)
    b.add_argument("--runs", type=int, default=2)
    b.add_argument("--prompt")
    b.add_argument("--no-think", action="store_true", help="disable thinking via chat_template_kwargs")
    b.add_argument("--no-load", action="store_true", help="use already-loaded models as-is")
    b.add_argument("--json", action="store_true")
    b.set_defaults(fn=cmd_bench)
    t = sub.add_parser("tune", help="write best-practice Load + Inference defaults for a model into LM Studio")
    t.add_argument("model", help="model key (lms ls)")
    t.add_argument("--profile", choices=list(PRESET_PROFILES), default="coding")
    t.add_argument("--context", type=int, help="context length (default: sized for --vram-gb)")
    t.add_argument("--vram-gb", type=float, default=8.0)
    t.add_argument("--gpu", default="max", help="GPU offload ratio: max | off | 0..1")
    t.add_argument("--moe-cpu", help="MoE expert layers forced to CPU: max | off | 0..1 (MoE models only)")
    t.add_argument("--moe-cache", type=int, help="MiB of VRAM to cache hot MoE experts (experimental; 0 = off)")
    t.add_argument("--kv", default="q8_0", choices=["f16", "q8_0", "q5_1", "q5_0", "q4_1", "q4_0", "iq4_nl"],
                   help="K/V cache quantization (q8_0 ~halves KV memory with negligible loss)")
    t.add_argument("--threads", type=int, help="CPU threads (default: physical cores)")
    t.add_argument("--reasoning-budget", type=int, help="max thinking tokens (default 4096 <5 GB, else 8192; 0 = off)")
    t.add_argument("--lmstudio-home")
    t.add_argument("--dry-run", action="store_true")
    t.set_defaults(fn=cmd_tune)
    d = sub.add_parser("delegate", help="hand a mechanical task to Cline on LM Studio (headless) in one folder")
    d.add_argument("prompt", nargs="?", help="task text, or '-' / piped stdin")
    d.add_argument("--cwd", required=True, help="the only folder Cline may work in")
    d.add_argument("--file", action="append", help="file Cline should read first (repeatable)")
    d.add_argument("--model", help="default: the loaded/preferred LLM (qwen/qwen3.5-9b)")
    d.add_argument("--plan", action="store_true", help="plan mode: read and answer, no edits")
    d.add_argument("--worktree", action="store_true", help="run in a detached git worktree (safest for edits)")
    d.add_argument("--thinking", default="low", choices=["none", "low", "medium", "high"])
    d.add_argument("--retries", type=int, default=3)
    d.add_argument("--max-seconds", type=int, default=900)
    d.add_argument("--max-summary", type=int, default=2000)
    d.add_argument("--rules", help="replace the default safety rules appended to the task")
    d.add_argument("--data-dir", help=f"Cline state dir (default {CLINE_DATA})")
    d.add_argument("--json", action="store_true")
    d.set_defaults(fn=cmd_delegate)
    g = sub.add_parser("digest", help="condense big files/logs into a short brief (map-reduce, local)")
    g.add_argument("files", nargs="+")
    g.add_argument("--focus", help="what to look for (default: errors and failure causes)")
    g.add_argument("--grep", help="regex prefilter: keep matching lines (+context) only")
    g.add_argument("--context", type=int, default=2, help="lines of context around --grep hits")
    g.add_argument("--tail", type=int, help="only the last N lines of each file")
    g.add_argument("--lines", type=int, default=15, help="max bullet points in the final brief")
    g.add_argument("--chunk-chars", type=int, default=48000, help="chars per part (~12K tokens, fits 32K context)")
    g.add_argument("--model")
    g.add_argument("--verbose", action="store_true")
    g.set_defaults(fn=cmd_digest)
    sv = sub.add_parser("savings", help="sum the offload ledger (tokens processed locally)")
    sv.add_argument("--since", help="ISO date/time prefix, e.g. 2026-11-28")
    sv.add_argument("--json", action="store_true")
    sv.set_defaults(fn=cmd_savings)
    ps = sub.add_parser("presets", help="write UM Inference presets (coding/general/vision/fast/creative)")
    ps.add_argument("--family", choices=list(SAMPLING), default="qwen35")
    ps.add_argument("--lmstudio-home")
    ps.set_defaults(fn=cmd_presets)
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    lm = LMStudio(a.base_url, a.token, a.timeout)
    try:
        return a.fn(lm, a)
    except LMError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
