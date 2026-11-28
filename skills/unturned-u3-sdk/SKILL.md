---
name: unturned-u3-sdk
description: Mod, extend, and test Unturned (AppID 304930) using SmartlyDressedGames/U3-SDK inside unturned-modder. Handles Steam/Unturned installation checks, Unity 2022.3.62f3 project rules, NetGen RPC regeneration, v1/v2 .dat/.asset generation, MasterBundles (.masterbundle + .hash), Mod Hooks, and in-game verification.
license: MIT
metadata:
  author: Mosberg
  upstream-repo: SmartlyDressedGames/U3-SDK
  steam-app-id: "304930"
  unity-version: 2022.3.62f3
  docs-revision: 2026-11-28
---

# Unturned + U3-SDK for Unturned Modder

References in this skill: [`references/u3-sdk-workflow.md`](references/u3-sdk-workflow.md) (U3-SDK setup,
`GameStartup.unity`, Net Gen, Play Mode gotchas) and [`references/asset-reference.md`](references/asset-reference.md)
(layers, `.dat`/`.asset` v2 schemas, Gun/Vehicle/Barricade properties, Mod Hooks). Every `u3_sdk_tool.py`
command below also runs as `um u3 <command>`.

## Hard Prerequisites & Safety Rules
1. **Steam + Unturned (AppID 304930) Must Be Ready:** `U3-SDK` loads large binary files, core assets, and Workshop mods directly from an installed Steam copy of *Unturned* (`https://store.steampowered.com/app/304930/Unturned/`). Before opening Unity or running Play Mode:
   - Verify Steam is running (`steam` / `steam.exe` process active).
   - Verify *Unturned* (`appmanifest_304930.acf` / `Unturned` install folder) is installed and `steam_appid.txt` (`304930`) is intact.
2. **Follow `mod-any-game` Safety & License Boundaries:**
   - Respect `SmartlyDressedGames/U3-SDK` source-available non-commercial license terms.
   - Never inject into BattlEye-protected public servers, write multiplayer cheats, or commit proprietary game binaries / `Library/` / `Temp/` folders into mod repositories.
   - Snapshot saves, profiles, and custom asset folders via `um backup create` before launching tests or running `-ResaveAssets`.
   - Ask the user before altering Steam/game directories, driving GUI automation (`um win`), or opening PRs (`um kb pr`).

## Toolbox (`scripts/u3_sdk_tool.py` or `um u3`, stdlib Python 3.10+)
| Command | What it does |
|---|---|
| `u3_sdk_tool.py doctor [--sdk-dir X]` | Checks Steam, Unturned, Unity 2022.3.62f3, Blender, uv/ffmpeg/um/lms, Sandbox mods, `Modules/`, and loader proxies (`winhttp.dll`/BepInEx). |
| `u3_sdk_tool.py init --out X [--with-animal]` | Scaffolds MasterBundle.dat (v6), a Supply, a Gun with a v2 Blueprint, an optional Animal, and MODLOG.md. |
| `u3_sdk_tool.py validate --dir X [--json] [--strict] [--vanilla]` | Syntax (next-line `{`/`[`, mismatched closers, unquoted `//`), GUID/ID rules, duplicate GUIDs and per-table IDs, `<Folder>/<Folder>.dat` discovery naming, MasterBundle.dat, `.hash`, and (`--vanilla`) ID collisions with the game. |
| `u3_sdk_tool.py ids --type Animal --count 10 --scan X` | Free IDs (per legacy ID table) plus fresh GUIDs. |
| `uv run --with UnityPy python u3_sdk_tool.py bundle F.masterbundle [--filter s] [--tree] [--check MOD]` | Lists bundle contents, dumps prefab hierarchies with layer and tag names, and checks that every `.dat` has the prefabs and audio it needs. |
| `u3_sdk_tool.py install --dir X [--dry-run] [--uninstall]` | Validates, then copies the mod into `Unturned/Sandbox/<name>`. |
| `u3_sdk_tool.py log [--mod X]` | Errors and warnings from `Logs/Client.log`, optionally only those mentioning your mod's folder or GUIDs. |
| `u3_sdk_tool.py launch --mode offline\|validate\|fast-code\|server [--windowed 1280x720] [--exec]` | Launch lines; always `Unturned.exe`, never `Unturned_BE.exe`. |
| `lmstudio_tool.py doctor\|chat\|vision\|review` | A local LLM/VLM through LM Studio (see the `lmstudio` skill). Advisory only. |

The Unity Editor bridge (`unity/Editor/UnturnedModderBridge.cs` → `Window > Unturned > Unturned Modder`) has:
- preflight checks, including the layers and tags from Unturned's TagManager;
- Item and Animal prefab setup;
- Animal prefab validation (it flags renderers on layer Agent, which are invisible);
- a texture importer fix-up (sRGB on, CPU readable off);
- a batch-mode MasterBundle build:
  `-executeMethod UnturnedModder.U3SDK.UnturnedModderBridge.BuildMasterBundleCli -bundleFolder Assets/X -bundleName x.masterbundle -out DIR [-multiplatform]`.

## Step-by-Step Workflow

### 1. Recon & Prior Art
1. Search existing field notes first:
   ```bash
   um kb search "unturned"
   um kb search "u3-sdk"
   ```
2. Run preflight + environment scan using the bundled helper and `um scan`:
   ```bash
   python3 scripts/u3_sdk_tool.py doctor --sdk-dir "<path-to-U3-SDK>"
   um scan "<path-to-Unturned-or-U3-SDK>"
   ```
3. Record the OS, *Unturned* Steam build ID, `U3-SDK` commit, Unity `2022.3.62f3` editor path, and chosen route (`Data/MasterBundle Workshop Mod`, `Custom Unity Build / Total Conversion`, or `Server/Client Module`) in `MODLOG.md`.

### 2. Choose the Right U3-SDK Route
- **Route A — Workshop Content / Asset Mod (`.dat`/`.asset` + `.masterbundle`):**
  - Best for new guns, vehicles, items, barricades, structures, NPCs, quests, vendors, and maps.
  - Keep custom assets in a dedicated folder (never inside `Assets/CoreMasterBundle`).
  - Export via `Window > Unturned > Master Bundle Tool` with **Multiplatform** enabled for release so `.masterbundle`, `_linux.masterbundle`, `_mac.masterbundle`, and `.masterbundle.hash` are generated.
- **Route B — Source Code Mod / Standalone Build (`U3-SDK` C# changes):**
  - Best for custom gameplay mechanics, new `Asset` / `Useable` subclasses, or total conversions.
  - Set Unity **Preferences > General > Script Changes While Playing** to **Recompile After Playing** (Unturned does not support hot-reloading).
  - **CRITICAL RPC STEP:** Any change to `[SteamCall]` / networking code requires regenerating RPCs manually in Unity:
    1. Open `Window > Unturned > Net Gen`.
    2. Click **Generate**.
    3. Tab out and back into Unity so generated scripts in `Assets/Runtime/Assembly-CSharp/NetGen` recompile.
  - Export test builds via `Window > Unturned > Build Tool > Build Test` (`Builds/Test/Unturned.exe`) or release builds via `Build Standalone Platforms` (configured via `Builds/Shared/ModInfo`).
  - **Mod License / Privacy:** You do not need to publish your mod's C# source code, provided distribution obeys the U3-SDK non-commercial license.
- **Route C — Visual Logic Without C# Rebuilds (Mod Hooks):**
  - Attach `Project.unitypackage` components (`ActivationEventHook`, `CollisionEventHook`, `TimerEventHook`, `UseableEventHook`, `UseableGunEventHook`, `VehicleEventHook`, `NPCGlobalEventHook`, `EffectSpawner`, `ItemSpawner`, etc.) directly to prefabs in Unity.

### 3. Critical Engine & Asset Rules (Prevent Silent Failures)
- **Unity Version & Color Space:** Use Unity `2022.3.62f3` (check `ProjectSettings/ProjectVersion.txt`). Set `Player Settings > Other Settings > Color Space` to **Linear** and enable `sRGB` on albedo textures, or assets will render washed out / too dark.
- **Play Mode Fast Iteration:**
  - Close Unity's **Hierarchy** window during Play Mode unless inspecting objects (Unturned uses flat top-level scene hierarchies that slow down the Unity Hierarchy UI).
  - Use U3-SDK Play Mode settings (`Auto Load Level` / `Auto Load Mode`) or launch options (`-ValidateAssets -ParseAssetMetadata -TimeOverlay -OfflineOnly`) to jump straight into singleplayer/editor with full asset diagnostics.
- **Data File Syntax (`.dat` / `.asset`):**
  - Opening `{` for dictionaries and `[` for lists **must be placed on the next line**, never on the same line as the key.
  - Inline `//` comments only work when the value is enclosed in `"quotes"`.
  - Prefer v2 list-based `Blueprints` (`CategoryTag`, `Operation`, `InputItems`, `OutputItems`) over legacy `Blueprint_#_` keys.
  - Legacy IDs `< 2000` are reserved for official content (use `>= 2000` or `Bypass_ID_Limit` where appropriate, and always assign a unique 32-char lowercase hex `GUID`).
- **Prefab & Layer Rules:**
  - Item root prefab (`Item.prefab`): Tag `Item` (4), Layer `13: Item`, BoxCollider min size `(0.2, 0.2, 0.2)`, child `Icon` transform for orthographic icon capture.
  - Equipables: `Animations.prefab` with `Animation` component (`Equip`, `Inspect`; plus `Aim_Start`, `Aim_Stop`, `Reload`, `Hammer`, `Sprint_Start`, `Sprint_Stop`, `UnjamChamber` for guns) and `Equip` AudioClip.
  - Gun prefab children: `Barrel`, `Grip`, `Sight`, `Tactical`, `Magazine` (optional `Caliber_#` children), `Eject`, optional `View`.
  - Mythical `Effect` transform orientation on cosmetics: `+Z` is up, `+Y` is forward (whereas third-person weapons use `+Y` up, `+Z` forward).
  - Navmesh meshes must have **CPU Readable** enabled; textures should be power-of-two (NPOT triggers warnings) with CPU Readable disabled except shirt/pants textures.
- **MasterBundle Integrity:**
  - Always include `MasterBundle.dat` (`Asset_Bundle_Name`, `Asset_Prefix`, `Asset_Bundle_Version 6` for Unity 2022 LTS) and the `.masterbundle.hash` file. Deleting `.hash` breaks server integrity checks.
  - For Workshop theft protection, create `AssetBundleCustomData` (`Right Click > Create > Unturned > Asset Bundle Custom Data`) at the bundle root with `Owner_Workshop_File_Id`.

### Animals (custom creatures), verified against U3-SDK source and the vanilla Wolf prefab
- **Bundle and dat.**
  - The bundle needs `Animal_Client`, `Animal_Server` and `Animal_Dedicated` (load fails without them), plus
    `Ragdoll`.
  - Put them at `Asset_Prefix/<dat folder>/`. The `.dat` is `<Folder>/<Folder>.dat` with `Type Animal` and
    `ID >= 50` (use >= 2000).
- **Layout.**
  - Root: layer 24 Agent, tag Agent. Server/dedicated get a `CharacterController`; the client gets a
    `CapsuleCollider` plus `Rigidbody`.
  - `Character` and its whole subtree are on **layer 23 Entity, tag Animal**. Renderers on Agent are invisible.
  - `Character` has a **legacy** `Animation` with `Idle`, `Walk`, `Run`, `Attack`, `Eat`, `Glance_0`,
    `Glance_1` and `Startle` (the counts must match the `*_Anim_Variants` keys).
  - It also needs `Character/Skeleton` (deactivated on death) and `Character/Model_0` (hidden on death).
  - Hit colliders sit under `Skeleton`, tagged Animal. A bone named `Spine` counts as a spine hit.
- **Ragdoll.**
  - Root → `Skeleton` (Rigidbody) with the same bone names. The pose is copied by name.
  - The game spawns it rotated +90° Y, so compensate on `Skeleton`.
- **Sound and loot.**
  - `Roars N` / `Panics N` load `Roar_#` / `Panic_#` (`.mp3`/`.ogg`).
  - Loot comes from `Reward_ID` (a spawn table; 523 = vanilla meat/pelt).
- **Damage.** Damage × the mode's `Animals.Damage_Multiplier`, then bleeding. 5–25 is sane (Wolf 10, Bear 20).
- **Testing.**
  - Use singleplayer with cheats: `/animal <id>` spawns 6 m ahead. Chat opens with J (VK 0x4A).
  - Load from `Unturned/Sandbox/<Mod>/` with no Workshop upload. Restart the game after rebuilding the bundle.
- Full write-up: `knowledge/games/unturned/custom-animals.md`.

### 4. Validate, Test In-Game & Document
1. Run offline lint & bundle verification before launching Unity/Unturned:
   ```bash
   python3 scripts/u3_sdk_tool.py validate --dir "<mod-folder>" --vanilla
   uv run --with UnityPy python scripts/u3_sdk_tool.py bundle "<mod>/<name>.masterbundle" --check "<mod>"
   python3 scripts/u3_sdk_tool.py install --dir "<mod-folder>"     # -> Unturned/Sandbox/<name>
   ```
2. Run in-game verification with `-ValidateAssets` and inspect `Logs/Client.log` with
   `python3 scripts/u3_sdk_tool.py log --mod "<mod-folder>"` (or `Unity Editor.log` in the U3-SDK root).
   Optional: `python3 scripts/lmstudio_tool.py vision "QA this screenshot" --image shot.png --json` for a local
   VLM first pass on screenshots; confirm anything it reports yourself.
3. Use in-game admin commands (`/give <guid>`, `/vehicle <guid>`, `/dialogue <guid>`, `/RunRewardList <guid>`, `/reload <guid>`) for rapid live iteration without restarting.
4. Capture visual proof via `um win` / `um video`, update `MODLOG.md`, and contribute discoveries via `um kb new --game "Unturned" --kind game`.
