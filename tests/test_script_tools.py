"""Tests for the stdlib tools in scripts/ (u3_sdk_tool.py, lmstudio_tool.py): uv run --with pytest pytest -q tests/test_script_tools.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lmstudio_tool as lt  # noqa: E402
import u3_sdk_tool as u3  # noqa: E402

GUID_A = "0123456789abcdef0123456789abcdef"
GUID_B = "fedcba9876543210fedcba9876543210"


def write(p: Path, text: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def kinds(issues):
    return [(i.severity, i.message.split(" ")[0]) for i in issues]


def test_good_file_is_clean(tmp_path):
    f = write(tmp_path / "Thing" / "Thing.dat", f"GUID {GUID_A}\nType Supply\nID 25000\n")
    write(tmp_path / "Thing" / "English.dat", "Name Thing\n")
    assert [i for i in u3.validate_dat_file(f) if i.severity != "info"] == []


def test_bom_is_ignored(tmp_path):
    f = tmp_path / "Thing" / "Thing.dat"
    f.parent.mkdir()
    f.write_bytes(("﻿" + f"GUID {GUID_A}\nType Supply\nID 25000\n").encode("utf-8"))
    assert not any("GUID" in i.message for i in u3.validate_dat_file(f))


def test_same_line_brace_and_unclosed(tmp_path):
    f = write(tmp_path / "A" / "A.dat", f"GUID {GUID_A}\nType Gun\nID 25001\nBlueprints [\n")
    msgs = [i.message for i in u3.validate_dat_file(f)]
    assert any("NEXT line" in m for m in msgs)


def test_mismatched_brackets(tmp_path):
    f = write(tmp_path / "A" / "A.dat", f"GUID {GUID_A}\nType Gun\nID 25001\nX\n[\n\t{{\n\t]\n")
    msgs = [i.message for i in u3.validate_dat_file(f)]
    assert any("closes" in m for m in msgs)


def test_unquoted_comment_and_quoted_ok(tmp_path):
    f = write(tmp_path / "A" / "A.dat", f'GUID {GUID_A}\nType Supply\nID 25000\nNote hi // c\nUrl "a//b"\n')
    hits = [i for i in u3.validate_dat_file(f) if "Unquoted" in i.message]
    assert len(hits) == 1 and hits[0].line == 4


def test_id_rules(tmp_path):
    f = write(tmp_path / "A" / "A.dat", f"GUID {GUID_A}\nType Supply\nID 1999\n")
    assert any(i.severity == "warn" and "reserved" in i.message for i in u3.validate_dat_file(f))
    f = write(tmp_path / "B" / "B.dat", f"GUID {GUID_A}\nType Supply\nID 70000\n")
    assert any(i.severity == "error" and "uint16" in i.message for i in u3.validate_dat_file(f))


def test_folder_name_mismatch_is_error(tmp_path):
    f = write(tmp_path / "Folder" / "Other.dat", f"GUID {GUID_A}\nType Supply\nID 25000\n")
    assert any("Not discovered" in i.message for i in u3.validate_dat_file(f))
    g = write(tmp_path / "Folder2" / "Asset.dat", f"GUID {GUID_A}\nType Supply\nID 25000\n")
    assert not any("Not discovered" in i.message for i in u3.validate_dat_file(g))


def test_duplicates_across_tree(tmp_path):
    write(tmp_path / "A" / "A.dat", f"GUID {GUID_A}\nType Supply\nID 25000\n")
    write(tmp_path / "B" / "B.dat", f"GUID {GUID_A}\nType Gun\nID 25000\n")  # same item table
    write(tmp_path / "C" / "C.dat", f"GUID {GUID_B}\nType Animal\nID 25000\n")  # separate animal table
    issues, stats = u3.validate_tree(tmp_path)
    msgs = [i.message for i in issues if i.severity == "error"]
    assert any("GUID" in m and "reused" in m for m in msgs)
    assert any(m.startswith("item ID 25000") for m in msgs)
    assert not any(m.startswith("animal ID") for m in msgs)


def test_masterbundle_dat_checks(tmp_path):
    f = write(tmp_path / "MasterBundle.dat", "Asset_Bundle_Name x.masterbundle\nAsset_Bundle_Version 5\n")
    msgs = [i.message for i in u3.validate_dat_file(f)]
    assert any("Asset_Prefix" in m for m in msgs)
    assert any("Asset_Bundle_Version 5" in m for m in msgs)


def test_deprecated_and_legacy_blueprint(tmp_path):
    f = write(tmp_path / "A" / "A.dat", f"GUID {GUID_A}\nType Gun\nID 25001\nSpread_Hip 1\nBlueprint_0_Type Gear\n")
    sev = {i.message.split("'")[1]: i.severity for i in u3.validate_dat_file(f) if "'" in i.message}
    assert sev.get("Spread_Hip") == "warn" and sev.get("Blueprint_0_Type") == "info"


def test_init_output_validates(tmp_path):
    assert u3.main(["init", "--out", str(tmp_path / "mod"), "--with-animal"]) == 0
    issues, stats = u3.validate_tree(tmp_path / "mod")
    assert [i for i in issues if i.severity == "error"] == []
    assert stats["guids"] == 3


def test_ids_skips_used(tmp_path, monkeypatch):
    monkeypatch.setattr(u3, "find_unturned_install", lambda *a, **k: None)
    write(tmp_path / "A" / "A.dat", f"GUID {GUID_A}\nType Animal\nID 30000\n")
    out = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: out.append(" ".join(map(str, a))))
    assert u3.main(["ids", "--type", "Animal", "--count", "2", "--start", "30000", "--scan", str(tmp_path), "--json"]) == 0
    data = json.loads("\n".join(out))
    assert [r["id"] for r in data["allocated"]] == [30001, 30002]


def test_lm_base_url_normalisation():
    assert lt.LMStudio("localhost:1234/v1").base == "http://localhost:1234"
    assert lt.LMStudio("http://127.0.0.1:5000/").base == "http://127.0.0.1:5000"


def test_lm_image_part_and_history(tmp_path):
    png = tmp_path / "a.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 16)
    msg = lt.user_message("hi", [str(png)])
    assert msg["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
    hist = tmp_path / "h.json"
    lt.save_history(str(hist), [{"role": "system", "content": "s"}, msg])
    saved = json.loads(hist.read_text(encoding="utf-8"))
    assert saved[1]["content"][1] == {"type": "text", "text": "[image omitted]"}
    assert lt.load_history(str(hist), "s")[0]["role"] == "system"


def test_lm_rejects_non_images(tmp_path):
    f = tmp_path / "x.txt"
    f.write_text("no")
    try:
        lt.image_part(str(f))
    except lt.LMError:
        return
    raise AssertionError("expected LMError")


def test_lm_pick_prefers_loaded_vlm(monkeypatch):
    lm = lt.LMStudio()
    monkeypatch.delenv("LM_STUDIO_VLM_MODEL", raising=False)
    monkeypatch.setattr(lm, "models", lambda: [
        {"id": "a", "type": "llm", "state": "loaded"},
        {"id": "b", "type": "vlm", "state": "not-loaded"},
        {"id": "c", "type": "vlm", "state": "loaded"}])
    assert lm.pick("vlm") == "c"
    assert lm.pick("llm") == "a"


def test_think_stripping():
    assert lt.THINK.sub("", "<think>hmm</think>\nAnswer").strip() == "Answer"


def test_lm_pick_uses_preference_when_nothing_loaded(monkeypatch):
    lm = lt.LMStudio()
    monkeypatch.delenv("LM_STUDIO_MODEL", raising=False)
    monkeypatch.setattr(lm, "models", lambda: [
        {"id": "ibm/granite-4-micro", "type": "llm", "state": "not-loaded"},
        {"id": "qwen/qwen3.5-9b", "type": "vlm", "state": "not-loaded"}])
    assert lm.pick("llm") == "qwen/qwen3.5-9b"


def test_sampling_profiles_follow_vendor_guidance():
    f = {x["key"]: x["value"] for x in lt.sampling_fields("qwen35", "coding", 8192)}
    assert f["llm.prediction.temperature"] == 0.6 and f["llm.prediction.topKSampling"] == 20
    assert f["llm.prediction.repeatPenalty"]["checked"] is False
    assert f["llm.prediction.reasoning.enableThinking"] is True
    assert f["llm.prediction.reasoning.budgetTokens"] == {"checked": True, "value": 8192}
    v = {x["key"]: x["value"] for x in lt.sampling_fields("qwen35", "vision")}
    assert v["llm.prediction.reasoning.enableThinking"] is False
    assert "llm.prediction.reasoning.budgetTokens" not in v
    g = {x["key"]: x["value"] for x in lt.sampling_fields("gemma4", "general")}
    assert g["llm.prediction.topKSampling"] == 64 and g["llm.prediction.temperature"] == 1.0
    assert lt.family("qwen35moe") == "qwen35" and lt.family("granite") == "default"


def test_merge_fields_keeps_unrelated_overrides():
    old = [{"key": "llm.load.llama.argumentsOverride", "value": {"enabled": True}},
           {"key": "llm.load.contextLength", "value": 4096}]
    new = lt.load_fields(6.5, False, 16384, 6, "max", None, "q8_0")
    merged = {x["key"]: x["value"] for x in lt.merge_fields(old, new)}
    assert merged["llm.load.llama.argumentsOverride"] == {"enabled": True}
    assert merged["llm.load.contextLength"] == 16384
    assert merged["llm.load.llama.kCacheQuantizationType"] == {"checked": True, "value": "q8_0"}
    assert "llm.load.numCpuExpertLayersRatio" not in merged
    moe = {x["key"]: x["value"] for x in lt.load_fields(22, True, 32768, 6, "max", None, "q8_0")}
    assert moe["llm.load.numCpuExpertLayersRatio"] == "max"


def test_request_params_thinking_toggle(monkeypatch):
    lm = lt.LMStudio()
    monkeypatch.setattr(lm, "models", lambda: [{"id": "q", "arch": "qwen35", "type": "vlm"}])
    p = lt.request_params(lm, "q", "vision")
    assert p["reasoning_effort"] == "none" and "max_tokens" not in p and p["top_k"] == 20
    p = lt.request_params(lm, "q", "coding")
    assert p["reasoning_effort"] == "medium" and p["max_tokens"] == lt.THINK_MAX_TOKENS
    assert lt.request_params(lm, "q", "coding", think=False)["reasoning_effort"] == "none"


# ---------------------------------------------------------------- offload (delegate / digest / savings)
def test_parse_cline_events_report():
    lines = [
        "not json",
        json.dumps({"type": "agent_event", "event": {"type": "content_start", "contentType": "tool",
                                                      "toolName": "editor", "input": {"path": "calc.py"}}}),
        json.dumps({"type": "agent_event", "event": {"type": "content_start", "contentType": "tool",
                                                      "toolName": "read_files", "input": {"paths": ["a.py", "calc.py"]}}}),
        json.dumps({"type": "run_result", "finishReason": "completed", "iterations": 3, "text": "Fixed add().",
                    "aggregateUsage": {"inputTokens": 100, "outputTokens": 7}, "model": {"id": "m"}}),
    ]
    rep = lt.parse_cline_events(lines)
    assert rep["finish"] == "completed" and rep["text"] == "Fixed add()."
    assert rep["tools"] == {"editor": 1, "read_files": 1}
    assert rep["paths"] == ["calc.py", "a.py"]
    assert rep["usage"]["inputTokens"] == 100


def test_prefilter_grep_and_collapse():
    text = "\n".join(["[1] ok", "[2] boot", "[3] Error: x", "[4] Error: x", "[5] Error: x", "[6] tail"])
    out = lt.prefilter(text, "error", 0)
    assert out.splitlines() == ["[3] Error: x", "    (previous line repeated 2 more times)"]
    assert "boot" in lt.prefilter(text, "error", 1)


def test_chunks_respect_size():
    parts = lt._chunks("".join(f"line {i}\n" for i in range(1000)), 500)
    assert len(parts) > 1 and all(len(p) <= 500 for p in parts)
    assert "".join(parts).count("\n") == 1000


def test_ledger_and_savings(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("UM_OFFLOAD_LEDGER", str(tmp_path / "l.jsonl"))
    lt.ledger_add({"cmd": "digest", "input_tokens": 10, "output_tokens": 2, "seconds": 6})
    lt.ledger_add({"cmd": "delegate", "input_tokens": 100, "output_tokens": 5, "seconds": 30})
    assert lt.main(["savings", "--json"]) == 0
    agg = json.loads(capsys.readouterr().out)["by_command"]
    assert agg["digest"]["input_tokens"] == 10 and agg["delegate"]["runs"] == 1
