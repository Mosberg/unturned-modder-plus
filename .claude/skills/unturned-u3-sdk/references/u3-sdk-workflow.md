---
title: SmartlyDressedGames/U3-SDK + Unturned (AppID 304930) Complete Modding Guide
game: Unturned
steam_appid: 304930
engine: unity
unity_version: 2022.3.62f3
route: u3-sdk-source-and-masterbundle
status: verified
humans: ["Mosberg"]
date: 2026-11-28
sources:
  - https://github.com/SmartlyDressedGames/U3-SDK
  - https://store.steampowered.com/app/304930/Unturned/
  - https://docs.smartlydressedgames.com/en/stable/u3-sdk/unity-project.html
  - Unturned Release 3.x Official Documentation (Nov 12, 2026)
agents:
  - AI Assistant
---

## Environment & Prerequisites
- **Steam & Base Game:** Steam **must be running** and **Unturned** (`https://store.steampowered.com/app/304930/Unturned/`, AppID `304930`) **must be installed locally**. `U3-SDK` loads large binary files, core assets, and subscribed Workshop mods directly from the Steam installation.
- **SDK Repository:** `https://github.com/SmartlyDressedGames/U3-SDK` (source-available under SDG's non-commercial license; `steam_appid.txt` contains `304930`).
- **Unity Editor:** `2022.3.62f3` via Unity Hub (verify in `ProjectSettings/ProjectVersion.txt`). Include **Linux Build Support (Mono)** and **Mac Build Support (Mono)** if exporting multiplatform MasterBundles or standalone builds.
- **Optional IDE:** Visual Studio with *Game development with Unity* + *.NET desktop development* workloads.
- **Entry Scene:** `Assets/GameStartup.unity`.

## Project Architecture (`U3-SDK`)
- `Assets/GameStartup.unity`: Bootstraps Steamworks (`AppID 304930`), loads binaries/assets from the Steam *Unturned* installation, and enters the main menu (or directly into a level if `Auto Load Level` / `Auto Load Mode` is set in Play Mode Settings).
- `Assets/Runtime/Assembly-CSharp/`: Core game C# codebase. Do **not** rename the `Assembly-CSharp` assembly definition, or script references inside existing AssetBundles/Mod Hooks will break.
- `Assets/Runtime/Assembly-CSharp/NetGen/`: Auto-generated RPC networking code. After editing any `[SteamCall]` / RPC definitions, run `Window > Unturned > Net Gen > Generate` and tab out/in of Unity to reimport.
- `Assets/Game/Sources/`: Source `.blend`/`.fbx` files; `Assets/CoreMasterBundle/`: Vanilla asset bundle layout (reference only—never place custom mod files here).
- `Builds/Test/` & `Builds/Shared/ModInfo`: Target output for `Window > Unturned > Build Tool` (`Build Test` and `Build Standalone Platforms`). Servers filter modded builds using the `Name` in `Builds/Shared/ModInfo`.

## Data & Asset Bundle Pipeline
- **MasterBundles (Required for modern mods):**
  - Every bundle root directory needs `MasterBundle.dat` with:
    - `Asset_Bundle_Name <name>.masterbundle`
    - `Asset_Prefix Assets/<YourBundleFolder>`
    - `Asset_Bundle_Version 6` (Unity 2022 LTS; legacy `3` enables unnecessary 2018 shader consolidation).
  - Export via `Window > Unturned > Master Bundle Tool`. Enable **Multiplatform** before shipping to produce `<name>.masterbundle`, `<name>_linux.masterbundle`, `<name>_mac.masterbundle`, and `<name>.masterbundle.hash`.
  - **Never delete `.masterbundle.hash`:** Servers use it to verify client bundle integrity across Windows/macOS/Linux.
  - Legacy `.content` bundles were removed in `3.22.4.0` (Feb 25, 2022).
- **`.dat` / `.asset` Syntax Rules:**
  - Key-value pairs separated by whitespace; keys are case-insensitive.
  - Child dictionaries `{` and lists `[` **must start on a new line** below the key.
  - Inline `//` comments require the value to be `"quoted"`.
  - V2 Blueprints (since `3.25.5.0`) use list syntax (`Blueprints [ { CategoryTag ... Operation ... InputItems [ ... ] OutputItems [ ... ] } ]`) instead of `Blueprint_#_` keys. You can auto-migrate legacy blueprints using `-ParseAssetMetadata -ResaveAssets` (always back up first!).

## High-Value Launch Options & Live Reload Commands
- **Validation & Debugging:** `-ValidateAssets -ParseAssetMetadata -TimeOverlay -UnredactedLogs`
- **Fast Code Iteration (skip Workshop/bundles):** `-SkipAssets -NoWorkshopSubscriptions -OfflineOnly`
- **UI & Graphics Testing:** `-Glazier=UIToolkit` (or `IMGUI`), `-Holiday=Halloween`, `-FrameRateLimit=144`
- **Live In-Game Console Commands (no restart needed):**
  - `/reload <guid>` — Hot-reloads modified `.dat`/`.asset` files (including `VehiclePhysicsProfileAsset`).
  - `/give <id_or_guid>/<amount>` — Spawns items or currency.
  - `/vehicle <id_or_guid>` — Spawns a vehicle.
  - `/dialogue <guid>` & `/RunRewardList <guid>` — Tests NPC dialogue trees and reward lists immediately.

## Verified Gotchas
1. **Symptom:** `U3-SDK` fails on Play in `Assets/GameStartup.unity` with missing binaries, Steamworks init failure, or empty asset lists.
   **Cause:** Steam client is not running, or *Unturned* (`304930`) is not installed on the local machine.
   **Fix:** Start Steam, log in, ensure *Unturned* (`304930`) is installed and up to date, verify `steam_appid.txt` is `304930`, then press Play.
2. **Symptom:** Unity Editor UI freezes or becomes sluggish when entering Play Mode.
   **Cause:** Unturned scenes keep thousands of GameObjects at the root hierarchy level for runtime performance, which slows Unity's Hierarchy window.
   **Fix:** Close Unity's **Hierarchy** tab before clicking Play.
3. **Symptom:** Custom C# gameplay changes compile, but multiplayer/singleplayer actions silently fail or throw RPC exceptions.
   **Cause:** Unturned singleplayer runs as a local one-player server and relies on generated RPC code.
   **Fix:** Run `Window > Unturned > Net Gen > Generate`, then unfocus and refocus the Unity Editor window.
4. **Symptom:** Textures/materials look washed out or far too dark in-game.
   **Cause:** Unity project Color Space left on Gamma instead of Linear.
   **Fix:** Set `Edit > Project Settings > Player > Other Settings > Color Space` to **Linear** and verify `sRGB` is checked on color textures.
5. **Symptom:** Parser ignores or swallows keys/lists in `.dat` or `.asset` files.
   **Cause:** `{` or `[` placed on the same line as the key, or unquoted value followed by `// comment`.
   **Fix:** Always put `{` and `[` on their own line, and wrap values in `"..."` whenever adding an inline `//` comment.
