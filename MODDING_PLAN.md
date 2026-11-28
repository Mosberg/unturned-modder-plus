# Unturned modding plan

Recon for this machine's Unturned install, by Mosberg (Unturned Modder), refreshed 2026-11-28 with the
`game-recon` skill. It holds the fixed starting facts; each mod keeps its own running `MODLOG.md`. Refresh it
with `um scan "Unturned"` and `um u3 doctor --sdk-dir <U3-SDK>`.

`<install>` below is the game folder: `C:\Program Files (x86)\Steam\steamapps\common\Unturned` here.

## Install and engine
- **Game:** Unturned **3.26.3.16**, Steam AppID 304930 (buildid 26977927). Client.log: "Game version:
  3.26.3.16 Engine version: 2022.3.62f3".
- **Engine:** Unity `2022.3.62f3`, Mono (managed .NET: `Unturned_Data/Managed/Assembly-CSharp.dll`), x64
  `Unturned.exe`. `Unturned_BE.exe` is the BattlEye launcher.
- **Source of truth:** a U3-SDK clone next to this repo (`../../Games/U3-SDK`), commit c8f74c4, "3.26.3.16
  Patch", matching the installed build.
- **Host:** native Windows 11 x64; no compatibility layer.

## Anti-cheat and online
- BattlEye ships with the game but applies only through `Unturned_BE.exe` and BattlEye-enabled servers.
- **Verdict:** modded tests launch `Unturned.exe` directly, offline (singleplayer, cheats on). Never join
  online servers with a mod loader (`winhttp.dll`, BepInEx) present. `um u3 launch` never starts
  `Unturned_BE.exe`.

## Saves, config, logs
- **Saves:** `<install>/Worlds` (singleplayer) and `%USERPROFILE%/AppData/LocalLow/Smartly Dressed Games/Unturned`.
  Back both up with `um backup create` before modded launches.
- **Config:** `<install>/Preferences.json`.
- **Logs:** `<install>/Logs/Client.log` (and `Client_Prev.log`), Unity's `Player.log`,
  `<install>/BepInEx/LogOutput.log` when BepInEx is active. Read them with `um u3 log --mod <name>` or
  `um local digest`.

## Loaders present
- BepInEx 5.4.23 (UnityDoorstop 4.6, `winhttp.dll` proxy, enabled), with an empty `BepInEx/plugins/`.
- Content mods don't need it; remove or rename `winhttp.dll` before playing on BattlEye servers.

## Routes

| Route | Use it for | Tools |
|---|---|---|
| **1. Content (default)** | Items, guns, vehicles, barricades, animals, NPCs, maps: `.dat`/`.asset` files plus a `.masterbundle`, loaded from `<install>/Sandbox/<mod>/` or the Workshop | `um u3`, `unity/Editor/UnturnedModderBridge.cs`, Unity `2022.3.62f3` |
| **2. Code (only when needed)** | Behaviour the data format can't express (capture mechanics, battles): BepInEx 5 + Harmony on the client, offline only | `um scan`, ILSpy on `Assembly-CSharp.dll`, the reverse-engineering skill |

Build bundles with the game's Unity version (`2022.3.62f3`). The official docs
([docs.smartlydressedgames.com](https://docs.smartlydressedgames.com)) still name 2021.3.29f1, which is stale.

## Lab
1. `um backup create --name unturned-worlds "<install>/Worlds"` before any modded launch.
2. Install mods into `<install>/Sandbox/<mod>` with `um u3 install --dir <mod>`.
3. Test with `um u3 launch --mode offline --windowed 1280x720 --exec`; in game `/animal <id>` spawns an animal
   (chat opens with J).
4. Kill the game by PID (`um win kill`) before reinstalling a bundle; a running game keeps the old one.
5. On an 8 GB GPU, `um local unload --all` before Unity builds and game sessions.

## Verified so far
- Content route: 302 custom animals (151 Gen 1 Pokémon plus shinies) spawn, render, run their AI, take damage,
  drop loot, ragdoll and play cries in game. See `knowledge/games/unturned/custom-animals.md`. That mod contains
  third-party IP and stays private.

## Open
- Natural spawning on maps needs map spawn tables (not attempted).
- Anything beyond the animal format (capture, battles) needs route 2.
