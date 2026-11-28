# The Unturned toolchain

How Unturned Modder connects to [SmartlyDressedGames/U3-SDK](https://github.com/SmartlyDressedGames/U3-SDK)
for *Unturned* (Steam AppID `304930`, Unity `2022.3.62f3`, Mono). Written by Mosberg. Until v0.3 this lived in
a separate `extension/unturned-modder-u3-sdk-extension/` pack with its own copies of the skills; it is now
part of the main tree, so an installed plugin exposes the Unturned skills too.

## Parts

| Path | Purpose |
|---|---|
| [`skills/unturned-u3-sdk/SKILL.md`](../../skills/unturned-u3-sdk/SKILL.md) | The workflow: routes, data syntax, prefab and layer rules, animals, testing |
| [`skills/unturned-u3-sdk/references/u3-sdk-workflow.md`](../../skills/unturned-u3-sdk/references/u3-sdk-workflow.md) | U3-SDK setup, `GameStartup.unity`, Net Gen, Play Mode gotchas |
| [`skills/unturned-u3-sdk/references/asset-reference.md`](../../skills/unturned-u3-sdk/references/asset-reference.md) | Layers, `.dat`/`.asset` v2 schemas, Gun/Vehicle/Barricade properties, Mod Hooks |
| [`skills/lmstudio/SKILL.md`](../../skills/lmstudio/SKILL.md) | Local LLM/VLM use: `.dat` review, screenshot QA, offloading |
| [`knowledge/games/unturned/custom-animals.md`](../../knowledge/games/unturned/custom-animals.md) | Field note, verified in game: 302 custom animals (prefab layout, layers, ragdoll, clips, Bedrock to Unity) |
| [`scripts/u3_sdk_tool.py`](../../scripts/u3_sdk_tool.py) (`um u3`) | `doctor`, `init`, `validate`, `ids`, `bundle`, `install`, `log`, `launch` |
| [`scripts/lmstudio_tool.py`](../../scripts/lmstudio_tool.py) (`um local`) | `doctor`, `models`, `load`/`unload`, `chat`, `vision`, `review`, `bench`, `tune`, `presets`, `delegate`, `digest`, `savings` |
| [`unity/Editor/UnturnedModderBridge.cs`](../../unity/Editor/UnturnedModderBridge.cs) | **Window > Unturned > Unturned Modder**: preflight, prefab setup, Animal validation, texture fix-up, masterbundle build |
| [`tests/test_script_tools.py`](../../tests/test_script_tools.py) | pytest suite for both scripts |

## The loop

```bash
um u3 doctor --sdk-dir <U3-SDK>
um u3 init --out MyMod --bundle-name my_mod --with-animal
um u3 ids --type Animal --count 5 --scan MyMod            # free IDs + fresh GUIDs
# ... build prefabs in Unity (Window > Unturned > Unturned Modder), export the masterbundle into MyMod/ ...
um u3 validate --dir MyMod --vanilla
uv run --with UnityPy python scripts/u3_sdk_tool.py bundle MyMod/my_mod.masterbundle --check MyMod
um local chat "Review this .dat after the validator" --file MyMod/Animals/Wolf/Wolf.dat
um local unload --all                                     # free the GPU before the game
um u3 install --dir MyMod                                 # -> <Unturned>/Sandbox/MyMod
um u3 launch --mode offline --windowed 1280x720 --exec
um u3 log --mod MyMod
um win shot shot.png --exe Unturned.exe
um local vision "QA: is the new animal visible and textured?" --image shot.png --json
```

## Using it in another workspace

The two scripts are single stdlib files: copy `scripts/u3_sdk_tool.py` (and `lmstudio_tool.py` if you want
the local models) and run them with `python`. For the editor bridge, copy
`unity/Editor/UnturnedModderBridge.cs` to `<project>/Assets/Editor/`; in a U3-SDK clone add it to
`.git/info/exclude`, and in a Workshop project also copy Unturned's `ProjectSettings/TagManager.asset` so layers
and tags match the game.

## Environment variables

| Variable | Used by | Meaning |
|---|---|---|
| `UNTURNED_DIR` | `um u3` | Unturned install folder if it isn't in a Steam library |
| `UNITY_EDITOR`, `BLENDER` | `um u3 doctor` | Editor / Blender executables |
| `LM_STUDIO_BASE_URL` | `um local` | Server (default `http://localhost:1234`) |
| `LM_API_TOKEN` | `um local` | Only if LM Studio server auth is on |
| `LM_STUDIO_MODEL`, `LM_STUDIO_VLM_MODEL` | `um local` | Default chat / vision models |
| `LM_STUDIO_TIMEOUT` | `um local` | Request timeout in seconds (300) |

## Safety

- **Offline only.** Launching `Unturned.exe` directly runs without BattlEye; use it offline/LAN only. The tools
  never start `Unturned_BE.exe` and never help bypass anti-cheat.
- **Loaders.** `doctor` warns about loader proxies (`winhttp.dll`, BepInEx) and `Modules/`. Remove or rename
  them before joining BattlEye servers.
- **What you send to models.** Model output is advisory. Never send game binaries, decompiled code, saves or
  keys to a model.

*Unturned* and the U3-SDK are by Smartly Dressed Games, which isn't affiliated with this project. The U3-SDK
keeps its own license.
