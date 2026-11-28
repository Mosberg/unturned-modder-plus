#!/usr/bin/env python3
"""
u3_sdk_tool.py — Unturned Modder helper for SmartlyDressedGames/U3-SDK & Unturned (AppID 304930).

Subcommands (all stdlib; `bundle` optionally uses UnityPy via `uv run --with UnityPy`):
  doctor     Steam, Unturned, Unity 2022.3.62f3, U3-SDK, Blender, loaders (BepInEx/winhttp.dll), Modules, Sandbox.
  init       Scaffold a mod workspace (MasterBundle.dat + Supply/Gun/Animal templates + MODLOG.md).
  validate   Lint .dat/.asset files: syntax, GUID/ID rules, duplicates, discovery naming, MasterBundle.dat.
  ids        Allocate free IDs and fresh GUIDs, checked against vanilla Bundles and your mod.
  bundle     List a .masterbundle's assets, dump prefab layers/tags, cross-check the prefabs each .dat needs.
  install    Copy a mod folder into <Unturned>/Sandbox/<name> (loads like a Workshop item); --uninstall removes it.
  log        Show the errors and warnings in Logs/Client.log, optionally only those mentioning your mod.
  launch     Print or run launch commands (offline, windowed, validate, fast-code, server). Never Unturned_BE.exe.

Exit codes: 0 ok, 1 errors found / failed check, 2 bad usage.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import uuid
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

STEAM_APP_ID = "304930"
EXPECTED_UNITY_VERSION = "2022.3.62f3"
MASTERBUNDLE_VERSION = "6"  # Unity 2022 LTS

# Key -> (severity, hint). "warn" = still parsed but superseded; "error" = removed/ignored by the game.
DEPRECATED_KEYS = {
    "Ballistic_Drop": ("warn", "Use Bullet_Gravity_Multiplier instead (3.23.7.0+)."),
    "Spread_Hip": ("warn", "Use Spread_Angle_Degrees instead (3.22.20.0+)."),
    "Delete_Empty_Magazines": ("warn", "Use Should_Delete_Empty_Magazines instead (3.30.3.0+)."),
    "Num_Steering_Tires": ("warn", "Use the WheelConfigurations list instead (3.23.4.0+)."),
    "Crawler": ("warn", "Use WheelConfigurations with SteeringMode CrawlerTrack instead (3.23.4.0+)."),
    "Supports_Mobile_Buildables": ("warn", "Use Buildable_Placement_Rule AlwaysAllow instead."),
    "Bleeding": ("warn", "Use Bleeding_Modifier instead."),
    "Broken": ("warn", "Use Bones_Modifier instead (on Consumables)."),
    "BladeID": ("warn", "Use BladeIDs and BladeID_# instead."),
}
LEGACY_BLUEPRINT = re.compile(r"^Blueprint_\d+_", re.I)

LOCALIZATION_NAMES = {
    "english", "french", "german", "russian", "spanish", "chinese", "japanese", "korean", "portuguese",
    "polish", "brazilian", "czech", "dutch", "italian", "swedish", "turkish", "ukrainian", "latam",
    "schinese", "tchinese", "finnish", "norwegian", "danish", "hungarian", "romanian", "bulgarian", "greek",
    "thai", "vietnamese", "arabic", "indonesian",
}

# Prefab names AnimalAsset/ItemAsset etc. load from the bundle (verified in U3-SDK source for Animal).
REQUIRED_BUNDLE_OBJECTS = {
    "animal": ["Animal_Client", "Animal_Server", "Animal_Dedicated"],
    "animal?": ["Ragdoll"],  # optional but strongly recommended
}

# Unturned layers (LayerMasks.cs) and the vanilla Wolf prefab layout read from core.masterbundle.
LAYERS = {0: "Default", 1: "TransparentFX", 2: "Ignore Raycast", 4: "Water", 5: "UI", 8: "Logic", 9: "Player",
          10: "Enemy", 11: "Viewmodel", 12: "Debris", 13: "Item", 14: "Resource", 15: "Large", 16: "Medium",
          17: "Small", 18: "Sky", 19: "Environment", 20: "Ground", 21: "Clip", 22: "Navmesh", 23: "Entity",
          24: "Agent", 25: "Ladder", 26: "Vehicle", 27: "Barricade", 28: "Structure", 29: "Tire", 30: "Trap",
          31: "Ground2"}
# Tags: Unity built-ins, then Unturned's TagManager custom tags stored as 20000 + index.
_CUSTOM_TAGS = ["Logic", "Enemy", "Viewmodel", "Debris", "Item", "Resource", "Large", "Medium", "Small", "Sky",
                "Environment", "Water", "Ground", "Clip", "Navmesh", "Zombie", "Agent", "Ladder", "Vehicle",
                "Barricade", "Structure", "Tire", "Trap", "Ground2", "Animal", "UI", "Border", "Viewport", "Node"]
TAGS = {0: "Untagged", 1: "Respawn", 2: "Finish", 3: "EditorOnly", 5: "MainCamera", 6: "Player",
        7: "GameController", **{20000 + i: t for i, t in enumerate(_CUSTOM_TAGS)}}


# --------------------------------------------------------------------------------------------- helpers
@dataclass
class Issue:
    severity: str  # error | warn | info
    path: str
    line: int
    message: str

    def __str__(self) -> str:
        loc = f"{self.path}:{self.line}" if self.line else self.path
        return f"[{self.severity.upper():5}] {loc}: {self.message}"


def gen_guid() -> str:
    return uuid.uuid4().hex


def read_text(path: Path) -> str:
    # Vanilla .dat files start with a UTF-8 BOM; utf-8-sig strips it so "GUID" isn't read as "\ufeffGUID".
    return path.read_text(encoding="utf-8-sig", errors="replace")


def is_steam_running() -> bool:
    try:
        if platform.system() == "Windows":
            out = subprocess.check_output(["tasklist", "/FI", "IMAGENAME eq steam.exe"], text=True,
                                          stderr=subprocess.DEVNULL)
            return "steam.exe" in out.lower()
        res = subprocess.run(["pgrep", "-x", "steam"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return res.returncode == 0
    except Exception:
        return False


def find_steam_roots() -> list[Path]:
    system = platform.system()
    candidates: list[Path] = []
    if system == "Windows":
        for env_var in ("ProgramFiles(x86)", "ProgramFiles"):
            base = os.environ.get(env_var)
            if base:
                candidates.append(Path(base) / "Steam")
        candidates.extend([Path("C:/Steam"), Path("D:/Steam"), Path("D:/SteamLibrary"), Path("E:/SteamLibrary")])
    elif system == "Darwin":
        candidates.append(Path.home() / "Library/Application Support/Steam")
    else:
        candidates.extend([Path.home() / ".steam/steam", Path.home() / ".local/share/Steam",
                           Path.home() / ".var/app/com.valvesoftware.Steam/.local/share/Steam"])
    found: list[Path] = []
    for root in candidates:
        if root.exists() and root not in found:
            found.append(root)
            vdf = root / "steamapps" / "libraryfolders.vdf"
            if vdf.exists():
                for match in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8", errors="ignore")):
                    lib = Path(match.replace("\\\\", "/"))
                    if lib.exists() and lib not in found:
                        found.append(lib)
    return found


def find_unturned_install(override: str | None = None) -> Path | None:
    override = override or os.environ.get("UNTURNED_DIR")
    if override:
        p = Path(override)
        return p if p.exists() else None
    for root in find_steam_roots():
        game_dir = root / "steamapps" / "common" / "Unturned"
        if game_dir.exists():
            return game_dir
    return None


def find_unity_editor(version: str = EXPECTED_UNITY_VERSION) -> Path | None:
    env = os.environ.get("UNITY_EDITOR")
    if env and Path(env).exists():
        return Path(env)
    system = platform.system()
    candidates: list[Path] = []
    if system == "Windows":
        for base in (os.environ.get("ProgramFiles", "C:/Program Files"), "C:/UnityEditors", "C:/Unity Editors"):
            candidates.append(Path(base) / "Unity/Hub/Editor" / version / "Editor/Unity.exe")
            candidates.append(Path(base) / version / "Editor/Unity.exe")
    elif system == "Darwin":
        candidates.append(Path(f"/Applications/Unity/Hub/Editor/{version}/Unity.app/Contents/MacOS/Unity"))
    else:
        candidates.append(Path.home() / f"Unity/Hub/Editor/{version}/Editor/Unity")
    return next((c for c in candidates if c.exists()), None)


def find_blender() -> Path | None:
    env = os.environ.get("BLENDER")
    if env and Path(env).exists():
        return Path(env)
    w = shutil.which("blender")
    if w:
        return Path(w)
    if platform.system() == "Windows":
        base = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Blender Foundation"
        if base.exists():
            for d in sorted(base.iterdir(), reverse=True):
                exe = d / "blender.exe"
                if exe.exists():
                    return exe
    return None


def parse_dat(path: Path) -> dict[str, str]:
    """Top-level key/value pairs (first token = key). Good enough for GUID/Type/ID lookups."""
    out: dict[str, str] = {}
    depth = 0
    for raw in read_text(path).splitlines():
        s = raw.strip()
        if not s or s.startswith("//"):
            continue
        if s in ("{", "["):
            depth += 1
            continue
        if s in ("}", "]"):
            depth -= 1
            continue
        if depth == 0:
            parts = s.split(None, 1)
            out.setdefault(parts[0].strip('"'), parts[1].strip().strip('"') if len(parts) > 1 else "")
    return out


def is_localization(path: Path) -> bool:
    return path.stem.lower() in LOCALIZATION_NAMES


def iter_asset_files(root: Path):
    for f in sorted(root.rglob("*")):
        if f.is_file() and f.suffix.lower() in {".dat", ".asset"} and "Library" not in f.parts:
            yield f


def vanilla_ids(unturned: Path | None) -> dict[str, dict[int, str]]:
    """{type_category: {id: path}} from the game's Bundles (read-only)."""
    out: dict[str, dict[int, str]] = defaultdict(dict)
    if not unturned or not (unturned / "Bundles").exists():
        return out
    for f in iter_asset_files(unturned / "Bundles"):
        if is_localization(f) or f.name.lower() == "masterbundle.dat":
            continue
        try:
            d = parse_dat(f)
        except OSError:
            continue
        if d.get("ID", "").isdigit():
            out[id_category(d.get("Type", ""))][int(d["ID"])] = str(f)
    return out


# Unturned keeps separate legacy-ID tables per EAssetType; items share one table.
ITEM_TYPES = {"gun", "magazine", "sight", "tactical", "grip", "barrel", "melee", "supply", "food", "water",
              "medical", "clothing", "shirt", "pants", "hat", "backpack", "vest", "mask", "glasses", "throwable",
              "barricade", "structure", "storage", "trap", "tank", "generator", "fuel", "tool", "map", "key",
              "box", "refill", "fisher", "cloud", "optic", "beacon", "farm", "fire", "detonator", "charge",
              "library", "oil_pump", "sentry", "filter", "arrest_start", "arrest_end", "vehicle_repair_tool",
              "tire", "compass", "grower", "sign", "oil", "vehicle_paint_tool", "sentry_freeform"}


def id_category(type_name: str) -> str:
    t = type_name.strip().lower()
    if t in ITEM_TYPES:
        return "item"
    return t or "unknown"


# --------------------------------------------------------------------------------------------- doctor
def cmd_doctor(args: argparse.Namespace) -> int:
    print("=== Unturned Modder x U3-SDK Environment Doctor ===")
    ok = True

    def line(tag: str, msg: str) -> None:
        print(f"[{tag:4}] {msg}")

    steam_up = is_steam_running()
    line("OK" if steam_up else "WARN", f"Steam running: {steam_up}")
    if not steam_up:
        print("       -> U3-SDK Play Mode and the game need Steam running.")

    game = find_unturned_install(args.game_dir)
    if game:
        line("OK", f"Unturned (AppID {STEAM_APP_ID}): {game}")
        for sub, why in (("Extras/Sources", "Project.unitypackage for Workshop projects"),
                         ("Sandbox", "local mods load from here like Workshop items")):
            p = game / sub
            line("OK" if p.exists() else "INFO", f"{sub}: {'present' if p.exists() else 'missing'} ({why})")
        sandbox = game / "Sandbox"
        if sandbox.exists():
            mods = [d.name for d in sandbox.iterdir() if d.is_dir()]
            if mods:
                line("INFO", f"Sandbox mods: {', '.join(mods)}")
        mods_dir = game / "Modules"
        if mods_dir.exists():
            mods = [d.name for d in mods_dir.iterdir() if d.is_dir()]
            if mods:
                line("WARN", f"Modules/: {', '.join(mods)} -> BattlEye servers kick for unofficial modules.")
        proxies = [n for n in ("winhttp.dll", "version.dll", "dinput8.dll", "winmm.dll") if (game / n).exists()]
        if proxies or (game / "BepInEx").exists():
            line("WARN", f"Loader present ({', '.join(proxies) or 'BepInEx/'}): offline/LAN only. Rename the proxy "
                         "DLL before joining BattlEye servers.")
        if (game / "Logs" / "Client.log").exists():
            line("INFO", f"Log: {game / 'Logs' / 'Client.log'}")
    else:
        line("FAIL", f"Unturned (AppID {STEAM_APP_ID}) not found. Set UNTURNED_DIR or pass --game-dir.")
        ok = False

    unity = find_unity_editor()
    line("OK" if unity else "WARN", f"Unity {EXPECTED_UNITY_VERSION}: {unity or 'not found (set UNITY_EDITOR)'}")
    blender = find_blender()
    line("OK" if blender else "INFO", f"Blender: {blender or 'not found (only needed for model conversion)'}")
    for tool in ("uv", "ffmpeg", "um", "lms"):
        w = shutil.which(tool)
        line("OK" if w else "INFO", f"{tool}: {w or 'not on PATH'}")

    if args.sdk_dir:
        sdk = Path(args.sdk_dir).resolve()
        startup = sdk / "Assets" / "GameStartup.unity"
        line("OK" if startup.exists() else "FAIL", f"U3-SDK GameStartup.unity: {startup}")
        ok &= startup.exists()
        proj_ver = sdk / "ProjectSettings" / "ProjectVersion.txt"
        if proj_ver.exists():
            ver = proj_ver.read_text(encoding="utf-8", errors="ignore").splitlines()[0].split(":", 1)[-1].strip()
            line("OK" if ver == EXPECTED_UNITY_VERSION else "WARN", f"U3-SDK editor version {ver}")
        appid_file = sdk / "steam_appid.txt"
        if appid_file.exists():
            val = appid_file.read_text(encoding="utf-8", errors="ignore").strip()
            line("OK" if val == STEAM_APP_ID else "WARN", f"steam_appid.txt = {val}")
    return 0 if ok else 1


# --------------------------------------------------------------------------------------------- init
def cmd_init(args: argparse.Namespace) -> int:
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle_name = args.bundle_name
    asset_prefix = args.asset_prefix or f"Assets/{bundle_name}_Bundle"
    base_id = args.start_id
    if base_id < 2000:
        print("[FAIL] --start-id must be >= 2000 (lower IDs are reserved for official content).")
        return 2

    (out_dir / "MasterBundle.dat").write_text(
        f"Asset_Bundle_Name {bundle_name}.masterbundle\nAsset_Prefix {asset_prefix}\n"
        f"Asset_Bundle_Version {MASTERBUNDLE_VERSION}\n", encoding="utf-8")

    allocated: list[tuple[str, str, int, str]] = []

    def asset(folder: str, rel: str, body: str, english: str, kind: str, aid: int) -> str:
        guid = gen_guid()
        d = out_dir / rel / folder
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{folder}.dat").write_text(f"GUID {guid}\n{body.format(id=aid)}", encoding="utf-8")
        (d / "English.dat").write_text(english, encoding="utf-8")
        allocated.append((folder, kind, aid, guid))
        return guid

    supply_guid = asset("Custom_Alloy", "Items/Supplies", "Type Supply\nID {id}\nRarity Rare\nSize_X 1\nSize_Y 1\n",
                        "Name Custom Alloy\nDescription Forged component used in mod recipes.\n", "Supply", base_id)
    gun_body = """Type Gun
Useable Gun
Slot Primary
ID {id}
Rarity Epic
Size_X 4
Size_Y 2
Action Trigger
Semi
Auto
Firerate 5
Range 200
Ballistic_Travel 15
Bullet_Gravity_Multiplier 2.0
Spread_Angle_Degrees 1.2
Spread_Aim 0.25
Recoil_Min_X -0.5
Recoil_Max_X 0.5
Recoil_Min_Y 1.5
Recoil_Max_Y 2.2
Recover_X 0.7
Recover_Y 0.7
Player_Damage 42
Player_Skull_Multiplier 1.8
Player_Spine_Multiplier 1.0
Player_Arm_Multiplier 0.8
Player_Leg_Multiplier 0.8
Zombie_Damage 99
Zombie_Skull_Multiplier 2.0
Animal_Damage 50
Barricade_Damage 12
Structure_Damage 6
Vehicle_Damage 18
Resource_Damage 10
Magazine 6
Ammo_Min 15
Ammo_Max 30
Hook_Sight
Hook_Tactical
Hook_Grip
Hook_Barrel
Blueprints
[
	{{
		Name Craft_Custom_Carbine
		CategoryTag 7b82c125a5a54984b8bb26576b59e977
		Skill Craft
		Skill_Level 2
		InputItems
		[
			"SUPPLY x 2"
			"67 x 4"
		]
		OutputItems
		[
			"this"
		]
	}}
]
""".replace("SUPPLY", supply_guid)
    asset("Custom_Carbine", "Items/Guns", gun_body,
          "Name Custom Carbine\nDescription Modular carbine built with U3-SDK and Unturned Modder.\n", "Gun",
          base_id + 1)
    if args.with_animal:
        animal_body = """Type Animal
ID {id}

Speed_Run 12
Speed_Walk 4
Behaviour Defense
Health 100
Regen 1
Damage 10

Reward_ID 523
Reward_XP 10
Reward_Min 1
Reward_Max 2

Roars 0
Panics 0

Attack_Anim_Variants 1
Eat_Anim_Variants 1
Glance_Anim_Variants 2
Startle_Anim_Variants 1
"""
        asset("Custom_Critter", "Animals", animal_body, "Name Custom Critter\n", "Animal", base_id + 2)
        print("     - Animal needs Animal_Client/Animal_Server/Animal_Dedicated(+Ragdoll) prefabs in the bundle at "
              f"{asset_prefix}/Animals/Custom_Critter/ (see knowledge/games/unturned/custom-animals.md).")

    modlog = out_dir / "MODLOG.md"
    if not modlog.exists():
        rows = "\n".join(f"- `{n}` ({k}): ID `{i}`, GUID `{g}`" for n, k, i, g in allocated)
        modlog.write_text(f"""# MODLOG — {bundle_name}

## Environment
- **Game:** Unturned (Steam AppID {STEAM_APP_ID})
- **SDK:** SmartlyDressedGames/U3-SDK (Unity {EXPECTED_UNITY_VERSION})
- **MasterBundle:** `{bundle_name}.masterbundle` (`Asset_Prefix {asset_prefix}`, Version `{MASTERBUNDLE_VERSION}`)

## Allocated IDs & GUIDs
{rows}

## Log
- Scaffolded MasterBundle and v2 `.dat` assets via `u3_sdk_tool.py init`.
""", encoding="utf-8")

    print(f"[OK] Scaffolded U3-SDK mod workspace at: {out_dir}")
    print(f"     - MasterBundle.dat -> {bundle_name}.masterbundle (Asset_Bundle_Version {MASTERBUNDLE_VERSION})")
    for n, k, i, g in allocated:
        print(f"     - {k} {n}: ID {i} ({g})")
    return 0


# --------------------------------------------------------------------------------------------- validate
def _unquoted_comment(s: str) -> bool:
    in_quotes = escaped = False
    for i, ch in enumerate(s):
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == '"':
            in_quotes = not in_quotes
            continue
        if not in_quotes and s[i:i + 2] == "//":
            # URLs such as http://... inside an unquoted value are still swallowed, so flag those too.
            return True
    return False


def validate_dat_file(path: Path) -> list[Issue]:
    issues: list[Issue] = []
    p = str(path)
    text = read_text(path)
    lines = text.splitlines()
    depth: list[tuple[str, int]] = []
    keys_seen: dict[str, int] = {}
    has_guid = has_type = False
    loc = is_localization(path)
    is_mb = path.name.lower() == "masterbundle.dat"

    for idx, raw in enumerate(lines, start=1):
        s = raw.strip()
        if not s or s.startswith("//"):
            continue
        if re.match(r'^"?[A-Za-z0-9_.#-]+"?\s+[\{\[]\s*$', s):
            issues.append(Issue("error", p, idx, "Opening '{' / '[' must be on the NEXT line, not after the key."))
        if "//" in s and _unquoted_comment(s):
            issues.append(Issue("warn", p, idx, "Unquoted '//' becomes part of the value; quote the value or move "
                                               "the comment to its own line."))
        if s in ("{", "["):
            depth.append((s, idx))
            continue
        if s in ("}", "]"):
            want = "{" if s == "}" else "["
            if not depth:
                issues.append(Issue("error", p, idx, f"Unmatched closing '{s}'."))
            elif depth[-1][0] != want:
                issues.append(Issue("error", p, idx, f"'{s}' closes '{depth[-1][0]}' opened on line {depth[-1][1]}."))
                depth.pop()
            else:
                depth.pop()
            continue

        parts = s.split(None, 1)
        key = parts[0].strip('"')
        val = parts[1].strip() if len(parts) > 1 else ""
        kl = key.lower()
        if not depth:
            if kl in keys_seen and not loc:
                issues.append(Issue("warn", p, idx, f"Duplicate key '{key}' (first on line {keys_seen[kl]}); the "
                                                   "parser keeps one of them."))
            keys_seen.setdefault(kl, idx)
        if kl == "guid" and not depth:
            has_guid = True
            g = val.strip('"')
            if not re.fullmatch(r"[0-9a-fA-F]{32}", g):
                issues.append(Issue("error", p, idx, f"Invalid GUID '{g}' (expected 32 hex chars, no dashes)."))
        elif kl == "type" and not depth:
            has_type = True
        elif kl == "id" and not depth:
            if not val.isdigit():
                issues.append(Issue("error", p, idx, f"ID '{val}' is not an unsigned integer."))
            else:
                n = int(val)
                if n > 65535:
                    issues.append(Issue("error", p, idx, f"ID {n} exceeds uint16 (65535)."))
                elif 0 < n < 2000:
                    issues.append(Issue("warn", p, idx, f"ID {n} is in the range reserved for official content "
                                                       "(< 2000). Use >= 2000."))
        if key in DEPRECATED_KEYS or kl in {k.lower() for k in DEPRECATED_KEYS}:
            sev, hint = next(v for k, v in DEPRECATED_KEYS.items() if k.lower() == kl)
            issues.append(Issue(sev, p, idx, f"Deprecated property '{key}'. {hint}"))
        if LEGACY_BLUEPRINT.match(key) and not depth:
            issues.append(Issue("info", p, idx, f"Legacy '{key}'; prefer the v2 'Blueprints' list (3.25.5.0+). "
                                               "-ParseAssetMetadata -ResaveAssets converts them."))

    for opener, line in depth:
        issues.append(Issue("error", p, line, f"Unclosed '{opener}'."))

    if is_mb:
        d = parse_dat(path)
        for k in ("Asset_Bundle_Name", "Asset_Prefix"):
            if k not in d:
                issues.append(Issue("error", p, 0, f"MasterBundle.dat is missing '{k}'."))
        ver = d.get("Asset_Bundle_Version")
        if ver is None:
            issues.append(Issue("warn", p, 0, "No Asset_Bundle_Version; Unity 2022 bundles use 6."))
        elif ver != MASTERBUNDLE_VERSION:
            issues.append(Issue("warn", p, 0, f"Asset_Bundle_Version {ver}; Unity {EXPECTED_UNITY_VERSION} is "
                                              f"{MASTERBUNDLE_VERSION}."))
        name = d.get("Asset_Bundle_Name")
        if name and not (path.parent / name).exists():
            issues.append(Issue("warn", p, 0, f"Bundle '{name}' not found next to MasterBundle.dat (not built yet?)."))
    elif not loc:
        if not has_guid:
            issues.append(Issue("error", p, 0, "Missing 'GUID'."))
        if not has_type:
            issues.append(Issue("error", p, 0, "Missing 'Type'."))
        folder = path.parent.name
        if path.suffix.lower() == ".dat" and path.stem != folder and path.name != "Asset.dat":
            issues.append(Issue("error", p, 0, f"Not discovered: the game loads '<Folder>/<Folder>.dat' "
                                              f"('{folder}.dat') or 'Asset.dat', not '{path.name}'."))
        if not any((path.parent / f"{n.capitalize()}.dat").exists() for n in ("english",)):
            issues.append(Issue("info", p, 0, "No English.dat next to it (the asset shows without a name)."))
    return issues


def validate_tree(target: Path) -> tuple[list[Issue], dict]:
    issues: list[Issue] = []
    guids: dict[str, list[str]] = defaultdict(list)
    ids: dict[tuple[str, int], list[str]] = defaultdict(list)
    dat_count = bundle_count = 0
    for f in iter_asset_files(target):
        dat_count += 1
        issues.extend(validate_dat_file(f))
        if is_localization(f) or f.name.lower() == "masterbundle.dat":
            continue
        d = parse_dat(f)
        if re.fullmatch(r"[0-9a-fA-F]{32}", d.get("GUID", "")):
            guids[d["GUID"].lower()].append(str(f))
        if d.get("ID", "").isdigit():
            ids[(id_category(d.get("Type", "")), int(d["ID"]))].append(str(f))
    for g, fs in guids.items():
        if len(fs) > 1:
            issues.append(Issue("error", fs[0], 0, f"GUID {g} reused by {len(fs)} files: {', '.join(fs[1:])}"))
    for (cat, i), fs in ids.items():
        if len(fs) > 1 and i:
            issues.append(Issue("error", fs[0], 0, f"{cat} ID {i} reused by {len(fs)} files: {', '.join(fs[1:])}"))
    for f in sorted(target.rglob("*.masterbundle")):
        bundle_count += 1
        if f.stem.endswith(("_linux", "_mac")):
            continue
        if not f.with_name(f.name + ".hash").exists():
            issues.append(Issue("warn", str(f), 0, "No .masterbundle.hash: fine for singleplayer/Sandbox, required "
                                                  "for servers (export with Multiplatform)."))
        if not (f.parent / "MasterBundle.dat").exists():
            issues.append(Issue("error", str(f), 0, f"Missing 'MasterBundle.dat' in {f.parent}."))
    return issues, {"dat_files": dat_count, "bundles": bundle_count, "guids": len(guids), "ids": len(ids)}


def cmd_validate(args: argparse.Namespace) -> int:
    target = Path(args.dir).resolve()
    if not target.exists():
        print(f"[FAIL] Directory does not exist: {target}")
        return 2
    issues, stats = validate_tree(target)
    if args.vanilla:
        van = vanilla_ids(find_unturned_install(args.game_dir))
        for f in iter_asset_files(target):
            if is_localization(f) or f.name.lower() == "masterbundle.dat":
                continue
            d = parse_dat(f)
            if d.get("ID", "").isdigit():
                cat = id_category(d.get("Type", ""))
                hit = van.get(cat, {}).get(int(d["ID"]))
                if hit:
                    issues.append(Issue("error", str(f), 0, f"{cat} ID {d['ID']} collides with vanilla {hit}"))
    order = {"error": 0, "warn": 1, "info": 2}
    shown = [i for i in issues if order[i.severity] <= order[args.min_severity]]
    errors = sum(i.severity == "error" for i in issues)
    warns = sum(i.severity == "warn" for i in issues)
    if args.json:
        print(json.dumps({"target": str(target), "stats": stats, "errors": errors, "warnings": warns,
                          "issues": [asdict(i) for i in shown]}, indent=2))
    else:
        print(f"Scanned {stats['dat_files']} .dat/.asset file(s) and {stats['bundles']} .masterbundle(s) in {target}")
        for i in sorted(shown, key=lambda x: (order[x.severity], x.path, x.line)):
            print(i)
        print(f"{errors} error(s), {warns} warning(s)" + ("" if errors or warns else " — all good."))
    return 1 if errors or (args.strict and warns) else 0


# --------------------------------------------------------------------------------------------- ids
def cmd_ids(args: argparse.Namespace) -> int:
    cat = id_category(args.type)
    used: set[int] = set(vanilla_ids(find_unturned_install(args.game_dir)).get(cat, {}).keys())
    for d in args.scan or []:
        for f in iter_asset_files(Path(d)):
            if is_localization(f):
                continue
            dd = parse_dat(f)
            if dd.get("ID", "").isdigit() and id_category(dd.get("Type", "")) == cat:
                used.add(int(dd["ID"]))
    out, i = [], max(args.start, 2000)
    while len(out) < args.count and i <= 65535:
        if i not in used:
            out.append(i)
        i += 1
    rows = [{"id": n, "guid": gen_guid()} for n in out]
    if args.json:
        print(json.dumps({"type": args.type, "category": cat, "allocated": rows}, indent=2))
    else:
        print(f"# {len(rows)} free {cat} IDs from {args.start} (checked {len(used)} in use)")
        for r in rows:
            print(f"ID {r['id']}  GUID {r['guid']}")
    return 0 if len(rows) == args.count else 1


# --------------------------------------------------------------------------------------------- bundle
def _load_unitypy():
    try:
        import UnityPy  # type: ignore
        return UnityPy
    except ImportError:
        print("[FAIL] UnityPy is required: uv run --with UnityPy python scripts/u3_sdk_tool.py bundle ...",
              file=sys.stderr)
        return None


def _go_tree(go, depth: int = 0, lines: list[str] | None = None, max_depth: int = 6) -> list[str]:
    lines = [] if lines is None else lines
    comps = []
    tr = None
    for c in go.m_Component:
        ptr = getattr(c, "component", c)
        try:
            o = ptr.read()
        except Exception:
            comps.append("?")
            continue
        n = type(o).__name__
        if n == "Transform":
            tr = o
        else:
            comps.append(n)
    lines.append(f"{'  ' * depth}{go.m_Name}  layer={go.m_Layer}({LAYERS.get(go.m_Layer, '?')}) "
                 f"tag={TAGS.get(go.m_Tag, go.m_Tag)}  {comps}")
    if tr is not None and depth < max_depth:
        for ch in tr.m_Children:
            try:
                _go_tree(ch.read().m_GameObject.read(), depth + 1, lines, max_depth)
            except Exception:
                pass
    return lines


def cmd_bundle(args: argparse.Namespace) -> int:
    upy = _load_unitypy()
    if upy is None:
        return 2
    path = Path(args.file)
    env = upy.load(str(path))
    cont = env.container
    names = sorted(cont.keys())
    flt = args.filter.lower() if args.filter else None
    shown = [n for n in names if not flt or flt in n]
    if args.tree:
        for n in shown:
            if n.endswith(".prefab"):
                print(f"== {n}")
                print("\n".join(_go_tree(cont[n].read())))
        return 0
    if not args.check:
        print(f"{len(names)} assets in {path.name}" + (f" ({len(shown)} match '{args.filter}')" if flt else ""))
        for n in shown[: args.limit]:
            print("  " + n)
        return 0
    # Cross-check: every .dat under --check needs its prefabs at Asset_Prefix/<rel dir>/<Name>.prefab
    mod = Path(args.check)
    mb = parse_dat(mod / "MasterBundle.dat") if (mod / "MasterBundle.dat").exists() else {}
    prefix = mb.get("Asset_Prefix", "").strip("/").lower()
    have = set(names)
    bad = 0
    for f in iter_asset_files(mod):
        if is_localization(f) or f.name.lower() == "masterbundle.dat":
            continue
        t = parse_dat(f).get("Type", "").lower()
        need = REQUIRED_BUNDLE_OBJECTS.get(t, [])
        opt = REQUIRED_BUNDLE_OBJECTS.get(t + "?", [])
        rel = f.parent.relative_to(mod).as_posix().lower()
        for n in need + opt:
            key = f"{prefix}/{rel}/{n.lower()}.prefab"
            if key not in have:
                sev = "warn" if n in opt else "error"
                bad += sev == "error"
                print(Issue(sev, str(f), 0, f"bundle has no '{key}'"))
        for k in ("Roars", "Panics"):
            want = parse_dat(f).get(k, "0")
            prefix_name = "roar_" if k == "Roars" else "panic_"
            for i in range(int(want) if want.isdigit() else 0):
                if not any(h.startswith(f"{prefix}/{rel}/{prefix_name}{i}.") for h in have):
                    bad += 1
                    print(Issue("error", str(f), 0, f"{k} {want} but no {prefix_name}{i}.(ogg|mp3|wav) in bundle"))
    print(f"{'OK' if not bad else 'FAIL'}: checked {mod} against {path.name} ({len(names)} assets)")
    return 1 if bad else 0


# --------------------------------------------------------------------------------------------- install / log
def cmd_install(args: argparse.Namespace) -> int:
    game = find_unturned_install(args.game_dir)
    if not game:
        print("[FAIL] Unturned not found (set UNTURNED_DIR or --game-dir).")
        return 1
    src = Path(args.dir).resolve()
    name = args.name or src.name
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        print(f"[FAIL] Unsafe mod folder name '{name}'.")
        return 2
    dst = game / "Sandbox" / name
    if args.uninstall:
        if not dst.exists():
            print(f"[INFO] Nothing installed at {dst}")
            return 0
        print(f"{'Would remove' if args.dry_run else 'Removing'} {dst}")
        if not args.dry_run:
            shutil.rmtree(dst)
        return 0
    if not (src / "MasterBundle.dat").exists() and not any(src.rglob("*.dat")):
        print(f"[FAIL] {src} has no MasterBundle.dat or .dat files.")
        return 1
    issues, _ = validate_tree(src)
    errors = [i for i in issues if i.severity == "error"]
    if errors and not args.force:
        for i in errors[:20]:
            print(i)
        print(f"[FAIL] {len(errors)} validation error(s); fix them or pass --force.")
        return 1
    skip = {".manifest"} if not args.keep_manifests else set()
    files = [f for f in src.rglob("*") if f.is_file() and f.suffix.lower() not in skip and ".git" not in f.parts]
    print(f"{'Would copy' if args.dry_run else 'Copying'} {len(files)} files -> {dst}")
    if args.dry_run:
        return 0
    for f in files:
        t = dst / f.relative_to(src)
        t.parent.mkdir(parents=True, exist_ok=True)
        if not t.exists() or t.stat().st_mtime < f.stat().st_mtime or t.stat().st_size != f.stat().st_size:
            shutil.copy2(f, t)
    print("[OK] Installed. Restart Unturned to load new bundles; edited .dat files can use /reload in game.")
    return 0


LOG_PAT = re.compile(r"(error|exception|warning|missing|failed|invalid|unable|not found)", re.I)


def cmd_log(args: argparse.Namespace) -> int:
    game = find_unturned_install(args.game_dir)
    log = Path(args.file) if args.file else (game / "Logs" / "Client.log" if game else None)
    if not log or not log.exists():
        print("[FAIL] Client.log not found (pass --file).")
        return 1
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    needles = [n.lower() for n in (args.grep or [])]
    if args.mod:
        mod = Path(args.mod)
        needles.append(mod.name.lower())
        for f in iter_asset_files(mod):
            if not is_localization(f):
                d = parse_dat(f)
                if d.get("GUID"):
                    needles.append(d["GUID"].lower())
    hits = []
    for i, l in enumerate(lines):
        ll = l.lower()
        if needles and not any(n in ll for n in needles):
            continue
        if args.all or LOG_PAT.search(l):
            hits.append((i + 1, l))
    for n, l in hits[-args.tail:]:
        print(f"{n:6}: {l}")
    print(f"-- {len(hits)} matching line(s) in {log}")
    return 1 if any(re.search(r"error|exception", l, re.I) for _, l in hits) else 0


# --------------------------------------------------------------------------------------------- launch
def cmd_launch(args: argparse.Namespace) -> int:
    presets = {
        "offline": ["-OfflineOnly"],
        "validate": ["-ValidateAssets", "-ParseAssetMetadata", "-TimeOverlay", "-UnredactedLogs"],
        "fast-code": ["-SkipAssets", "-NoWorkshopSubscriptions", "-OfflineOnly", "-TimeOverlay",
                      "-LogAssemblyResolve"],
        "server": ["-batchmode", "-nographics", f"+secureserver/{args.server_name}"],
    }
    flags = list(presets[args.mode])
    if args.windowed and args.mode != "server":
        w, h = args.windowed.lower().split("x")
        flags += ["-window-mode", "windowed", "-screen-width", w, "-screen-height", h]
    flags += args.extra or []
    game = find_unturned_install(args.game_dir)
    system = platform.system()
    if game and system == "Windows":
        exe = game / "Unturned.exe"  # never Unturned_BE.exe: that path enables BattlEye
    elif game and system == "Linux":
        exe = game / ("Unturned_Headless.x86_64" if args.mode == "server" else "Unturned.x86_64")
    else:
        exe = Path("<UnturnedExecutable>")
    print(f"Launch command ({args.mode}):\n  \"{exe}\" {' '.join(flags)}")
    if args.mode != "server":
        print("Note: launching Unturned.exe directly runs without BattlEye; play offline/LAN only.")
    if args.exec:
        if not is_steam_running():
            print("[FAIL] Refusing to launch: Steam is not running.")
            return 1
        p = subprocess.Popen([str(exe), *flags], cwd=str(exe.parent))
        print(f"[OK] Started PID {p.pid} (stop it by exact PID: um win kill {p.pid})")
    return 0


# --------------------------------------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Unturned Modder helper for Unturned U3-SDK",
                                     formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument("--game-dir", help="Unturned install folder (default: Steam libraries or $UNTURNED_DIR)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("doctor", help="Check Steam, Unturned, Unity, U3-SDK, loaders and tools")
    p.add_argument("--sdk-dir", help="Path to a SmartlyDressedGames/U3-SDK clone")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("init", help="Scaffold a MasterBundle + v2 .dat mod workspace")
    p.add_argument("--out", required=True)
    p.add_argument("--bundle-name", default="custom_mod")
    p.add_argument("--asset-prefix", help="Unity Asset_Prefix (default Assets/<bundle>_Bundle)")
    p.add_argument("--start-id", type=int, default=25000)
    p.add_argument("--with-animal", action="store_true", help="Also scaffold an Animal asset")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("validate", help="Lint .dat/.asset files and MasterBundle layout")
    p.add_argument("--dir", required=True)
    p.add_argument("--json", action="store_true", help="Machine-readable output")
    p.add_argument("--strict", action="store_true", help="Warnings also fail")
    p.add_argument("--min-severity", choices=["error", "warn", "info"], default="warn")
    p.add_argument("--vanilla", action="store_true", help="Also check IDs against the game's Bundles")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("ids", help="Allocate free IDs + fresh GUIDs")
    p.add_argument("--type", default="Supply", help="Asset Type (items share one ID table)")
    p.add_argument("--count", type=int, default=5)
    p.add_argument("--start", type=int, default=25000)
    p.add_argument("--scan", action="append", help="Mod folder(s) whose IDs are taken (repeatable)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_ids)

    p = sub.add_parser("bundle", help="Inspect a .masterbundle (needs UnityPy)")
    p.add_argument("file")
    p.add_argument("--filter", help="Substring filter on asset paths")
    p.add_argument("--limit", type=int, default=200)
    p.add_argument("--tree", action="store_true", help="Dump prefab hierarchies with layers/tags/components")
    p.add_argument("--check", metavar="MOD_DIR", help="Check the prefabs each .dat in MOD_DIR needs")
    p.set_defaults(func=cmd_bundle)

    p = sub.add_parser("install", help="Copy a mod into <Unturned>/Sandbox/<name>")
    p.add_argument("--dir", required=True)
    p.add_argument("--name")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true", help="Install despite validation errors")
    p.add_argument("--keep-manifests", action="store_true")
    p.add_argument("--uninstall", action="store_true")
    p.set_defaults(func=cmd_install)

    p = sub.add_parser("log", help="Errors/warnings from Logs/Client.log")
    p.add_argument("--file")
    p.add_argument("--mod", help="Only lines mentioning this mod's folder name or GUIDs")
    p.add_argument("--grep", action="append")
    p.add_argument("--all", action="store_true", help="All matching lines, not just errors/warnings")
    p.add_argument("--tail", type=int, default=60)
    p.set_defaults(func=cmd_log)

    p = sub.add_parser("launch", help="Print or run launch commands")
    p.add_argument("--mode", choices=["offline", "validate", "fast-code", "server"], default="validate")
    p.add_argument("--windowed", metavar="WxH", help="e.g. 1280x720")
    p.add_argument("--server-name", default="DevServer")
    p.add_argument("--extra", nargs=argparse.REMAINDER, help="Extra flags (last)")
    p.add_argument("--exec", action="store_true")
    p.set_defaults(func=cmd_launch)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
