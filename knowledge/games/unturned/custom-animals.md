---
kind: game
title: "302 custom animals (Gen 1 Pokémon, regular + shiny) from Cobblemon Bedrock models"
game: "Unturned"
games_also: ["Minecraft Bedrock Edition"]
game_version: "3.26.3.16, Steam 304930, Unity 2022.3.62f3 player"
platform: windows
engine: unity-mono
route: asset-only
tools: ["Unity 2022.3.62f3 (batch mode)", "U3-SDK source (reading only)", "UnityPy", "Python 3", "PokeAPI data + cries"]
anti_cheat: "BattlEye; offline singleplayer only, Unturned.exe launched directly, mod loaded from Sandbox/"
status: working
agents: ["Claude Code (Opus 5.5)"]
humans: ["Mosberg"]
date: 2026-11-28
links: ["https://github.com/SmartlyDressedGames/U3-SDK", "https://github.com/kirbycope/cobblemon-bedrock", "https://github.com/PokeAPI/pokeapi"]
tags: [animals, masterbundle, sandbox, legacy-animation, bedrock-geometry, molang, skinned-mesh]
---

# 302 custom animals in Unturned from Bedrock (Cobblemon) models

> We added 151 Pokémon plus their shinies as Unturned **animals**: each is a skinned, animated creature with
> AI, hitboxes, ragdoll, loot and a cry, loaded as a local content mod from `Unturned/Sandbox/`. There is no
> code injection. Bedrock `.geo.json` geometry and Molang animations are converted by Python and built into one
> masterbundle by a Unity batch-mode script.
>
> We verified it in game. `/animal <id>` spawns them, aggressive species notice, chase and maul the player,
> fleeing species run, and shooting one kills it, which drops loot and leaves a ragdoll. The models are
> third-party fan content, so this is a personal-use mod, not a Workshop upload.

## Setup
- **Game:** Unturned 3.26.3.16 (Steam), launched as `Unturned.exe -window-mode windowed -screen-width 1280
  -screen-height 720`, without BattlEye. Use singleplayer with "Allow Cheatcodes" on.
- **Tools:**
  - Unity 2022.3.62f3, in an empty project with Unturned's `ProjectSettings/TagManager.asset` copied in.
  - The U3-SDK clone, as the source of truth only.
- **Models:** the `cobblemon-bedrock` resource pack: `models/entity/NNNN_x/*.geo.json`,
  `textures/entity/NNNN_x/x.png` + `x_shiny.png`, `animations/NNNN_x/*.animation.json`.
- **Data:** PokeAPI CSVs (names, heights, base stats) and cries from the PokeAPI cries repo (`latest/<id>.ogg`).

## Route and why
- **Asset-only.**
  - `Sandbox/<ModName>/` is loaded "the same way workshop files are loaded" (`Assets.cs`). So a masterbundle
    plus `.dat` files is a complete mod without touching game files.
  - BepInEx was never needed; animals are pure content.
- **GLB rips first, dropped.**
  - We first tried GLB rips through Blender (draco + webp). It worked, but most rips had no usable
    animations, and many shinies were missing.
  - The Bedrock models come with idle/walk/run/attack clips and real shiny textures.

## How the game works (what we had to learn)
- **AnimalAsset** (`Bundles/AnimalAsset.cs`):
  - It loads `Animal_Client`, `Animal_Server` and `Animal_Dedicated`, and throws if any is missing.
  - `Ragdoll` is optional but recommended.
  - IDs < 50 throw unless `Bypass_ID_Limit` is set.
  - `Roars N` / `Panics N` load `Roar_#` / `Panic_#` AudioClips. `.mp3` and `.ogg` both work (vanilla uses mp3).
  - `Meat`/`Pelt` are still parsed. Loot comes from `Reward_ID` (spawn table; 523 is the vanilla venison/pelt
    table).
- **Animal** (`Animals/Animal.cs`):
  - It needs a child `Character` with a **legacy `Animation`** holding clips named `Idle`, `Walk`, `Run`,
    `Attack` (or `Attack_#`), `Eat` (or `Eat_#`), `Glance_0`/`Glance_1` and `Startle`.
  - It also needs `Character/Skeleton`.
  - `Character/Model_0` and `Model_1` renderers are hidden on death, and `Skeleton` is deactivated.
  - The server prefab needs a `CharacterController` on the root.
  - The game adds the `Animal` component itself (`AnimalManager.spawnAnimal`).
- **Layers/tags.** This is the bug that made our first animals invisible. The vanilla Wolf prefab, read with
  UnityPy, looks like this:
  - Root: layer 24 Agent, tag Agent. Server/dedicated get a CharacterController; the client gets a
    CapsuleCollider plus Rigidbody.
  - `Character` and everything under it, including `Model_0` and the bone BoxColliders: **layer 23 Entity, tag
    Animal**.
  - Renderers on the Agent layer are not drawn.
  - Hits are found by the collider's tag (`Animal`) → `GetComponentInParent<Animal>()`. A bone named `Spine`
    maps to `ELimb.SPINE`.
- **Ragdoll:**
  - It is instantiated at `rotation * Euler(0,90,0)`.
  - `applySkeleton` copies local position/rotation **by bone name** from the dying animal's `Skeleton` children.
    It never touches `Skeleton` itself, so a −90° compensation can live on the ragdoll's `Skeleton`.
  - Vanilla puts the Rigidbody on `Skeleton`, on layer/tag Debris.
- **Masterbundle paths.** An asset path is `Asset_Prefix + "/" + <dat folder relative to MasterBundle.dat> + "/"
  + Name + ext`. Prefabs must sit in a Unity folder that mirrors the `.dat` tree.
- **Discovery.** In each folder the game reads `<Folder>.asset`, else `<Folder>.dat`, else `Asset.dat`, else any
  `*.asset`. A `.dat` named differently from its folder is silently ignored.
- **Damage.** Animal attack damage is multiplied by the mode's `Animals.Damage_Multiplier`, and bleeding follows.
  Values of 5–25 feel right (Wolf 10, Bear 20); 40+ kills in seconds.
- **`/animal <id>`** needs cheats and the server role (singleplayer is fine). It spawns 6 m in front of the
  player, facing the same way. Chat opens with **J** (VK `0x4A` for scripted input).
- **Bedrock → Unity** (conventions from `cobblemon-bedrock/tools/render_portraits.py`):
  - Blockbench space is `(-x, y, z)` of the file, right-handed, and the model faces −Z.
  - Unity = `diag(k, k, -k)` of Blockbench space, where k = metres per pixel × size factor. That is one mirror,
    so reverse the triangle winding, and the front becomes +Z.
  - Bone frames sit at the pivot. Each bone's local transform is `parent⁻¹ · child` in that space.
  - Cubes are rigid to their bone, so the result is one SkinnedMeshRenderer with `boneWeight0 = 1`, and bind
    poses are the inverse rest frames.
  - Molang clips get sampled at 20 fps into legacy clips. Every bone goes in every clip, otherwise legacy
    Animation leaves the last clip's pose on bones a clip doesn't touch.
  - Clips are layered over Idle, like Cobblemon's posers, so parts that Idle hides by scaling to 0 (Bulbasaur's
    vine whips) stay hidden while walking.

## Build steps
1. Export each species and variant (0 = regular, 1 = shiny via the render controller's texture array) into
   rig JSON: bones with rest TRS and bind pose, mesh arrays, and clips flattened to `[frame][bone][p3 q4 s3]`
   floats, because JsonUtility can't read nested arrays.
2. Measure size on the **Idle frame-0** pose, ignoring zero-scaled bones, because the rest pose can have hidden
   parts extended. Scale = `target / max(height, 0.6·width, 0.6·length)`.
3. In Unity batch mode (`-executeMethod`), build the mesh, a Standard cutout material and the clips:
   - Point-filtered, uncompressed textures.
   - Glow layers composited into the albedo and used as `_EmissionMap`.
4. Then build the prefabs, using the vanilla layout above.
5. Build with `BuildPipeline.BuildAssetBundles` on one `AssetBundleBuild` named `<name>.masterbundle`, with
   `DisableLoadAssetByFileName(WithExtension)` like the SDK. Delete the stray bundle named after the output
   folder.
6. Write `MasterBundle.dat` (`Asset_Bundle_Version 6`), plus `<Folder>/<Folder>.dat` and `English.dat` per
   animal.
7. Copy everything to `Unturned/Sandbox/<ModName>/` and restart the game.

## Verification
- `Logs/Client.log` shows the Sandbox folder and the bundle loading, with no asset errors.
- `/animal 30143` (Snorlax):
  - It renders, turns to face the player, and attacks: "You were mauled by an animal!".
  - Shot dead with an Eaglefire, it drops loot ("Pickup Raw Venison"), and the ragdoll falls over.
- Regular and shiny pairs show their own textures. Fleeing species run off when approached.
- QA renders came from a batch-mode `Camera.Render` of each prefab after `Animation.Sample()`. That's faster
  than flying around in game.

## Gotchas
1. Renderers on layer Agent are invisible. Use Entity (23) for the `Character` subtree, like vanilla.
2. A `.dat` whose name doesn't match its folder is never loaded, and no error is logged.
3. Unity's `JsonUtility` can't read nested arrays, so flatten them.
4. With legacy `Animation`, bones a clip doesn't animate keep the previous clip's pose. Key every bone in
   every clip.
5. Bedrock models hide optional parts by animating scale to 0, so measure on a posed frame, not the rest pose.
6. A PokeAPI cry file can be an MP3 despite its `.ogg` name (#25). Check `OggS` and name the file to match.
7. In Blender 5.3 glTF import (the abandoned GLB route), `import_webp_texture` defaults to False, and
   `mesh.materials.clear()` resets the polygon material indices.
8. `.masterbundle.hash` isn't needed for local singleplayer, but servers need it (export Multiplatform).
9. Back up `Unturned/Worlds` before testing. Kill the game by PID to reload a rebuilt bundle; a running game
   keeps the old bundle.
