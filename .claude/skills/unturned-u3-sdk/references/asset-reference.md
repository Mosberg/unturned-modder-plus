---
title: Unturned 3.x Asset Types, Layers, Mod Hooks & Quick Reference
game: Unturned
steam_appid: 304930
engine: unity
unity_version: 2022.3.62f3
route: data-and-mod-hooks-reference
status: verified
humans: ["Mosberg"]
date: 2026-11-28
sources:
  - Unturned Release 3.x Official Documentation (Nov 12, 2026)
agents:
  - AI Assistant
---

## Unity Layers Quick Reference
- `0: Default`, `1: TransparentFX`, `2: Ignore Raycast`, `4: Water`, `5: UI`
- `8: Logic` (editor gizmos/handles)
- `9: Player` (local player capsule client-side; all players server-side — `CollisionEventHook` only detects Layer 9!)
- `10: Enemy` (remote player hitboxes client-side; cosmetic `System_Hook` mythical layer)
- `11: Viewmodel` (first-person arms & weapon)
- `12: Debris` (ragdolls, grenades, fragments)
- `13: Item` (dropped items — required on `Item.prefab` root)
- `14: Resource` (trees, boulders, barricades attached to vehicles)
- `15: Large`, `16: Medium`, `17: Small` (level objects; `Small` has no physics collision)
- `18: Sky`, `19: Environment` (roads/grass), `20: Ground` (terrain), `21: Clip` (invisible player/vehicle collision)
- `22: Navmesh` (zombie-only invisible collision & Recast baking — mesh must be **CPU Readable**)
- `23: Entity` (zombie/animal hitboxes), `24: Agent` (zombie/animal capsules)
- `25: Ladder` (climbable trigger), `26: Vehicle`, `27: Barricade`, `28: Structure`, `29: Tire`, `30: Trap`

## Core Asset Classes & Required Headers
Every `.dat` / `.asset` requires `GUID` (32-char lowercase hex) and `Type` (plus unique `uint16 ID >= 2000` for items, animals, effects, spawns, etc.; `VehicleAsset` and `ObjectAsset` can rely on `GUID` alone).

- **Guns (`Type Gun`, `Useable Gun`, `Slot Primary|Secondary`, `Action Trigger|Bolt|Pump|Rail|String|Break|Rocket|Minigun`):**
  - Prefer `Bullet_Gravity_Multiplier` (default `4`, realistic `1`) over deprecated `Ballistic_Drop`.
  - Prefer `Spread_Angle_Degrees` over deprecated `Spread_Hip`.
  - Prefer `Should_Delete_Empty_Magazines` over deprecated `Delete_Empty_Magazines`.
  - Rate of fire in rounds/sec = `50 / (Firerate + 1)`.
  - Prefab hooks: `Barrel`, `Grip`, `Sight`, `Tactical`, `Magazine` (optional `Caliber_#`), `Eject`, optional `View` (and `Rope`, `Left`, `Right`, `Rest`, `Nock` for `Action String`).
- **Vehicles (`Type Vehicle`, `Engine Car|Plane|Blimp|Boat|Train`):**
  - Use modern `WheelConfigurations` list (`WheelColliderPath`, `ModelPath`, `ModelUseColliderPose`, `IsColliderPowered`, `SteeringMode`) instead of deprecated `Num_Steering_Tires` / `Steering_Tire_#` / `Crawler`.
  - Tune handling in bulk without rebundling via `VehiclePhysicsProfileAsset` (`Type SDG.Unturned.VehiclePhysicsProfileAsset`) and test live with `/reload <profile-guid>`.
- **Barricades (`Type Barricade`, `Useable Barricade`, `Build <EBuild>`) & Structures (`Type Structure`, `Useable Structure`, `Construct <EConstruct>`):**
  - Use `PlaceableProvidesCraftingTags` (list of Tag Asset GUIDs) for workstation capabilities (e.g., Heat Source `20f30322bbcc4b01a4f116d22b24c21a`).
- **NPCs, Dialogue, Quests & Vendors:**
  - `Type NPC`, `Type Dialogue`, `Type Quest`, `Type Vendor`, `Type RewardsList`, `Type SDG.Unturned.ItemCurrencyAsset`.
  - Rich text tags in NPC localization: `<name_npc>`, `<name_char>`, `<br>`, `<pause>`, `<color=rare>...</color>`.
- **Standalone Crafting & Blacklists:**
  - `Type SDG.Unturned.CraftingAsset` (v2 `Blueprints` list outside an item).
  - `Type SDG.Unturned.CraftingBlacklistAsset` (`Input_Items`, `Output_Items`, `Blueprints` with `BlueprintName`).

## Mod Hooks (No-Code Unity Components from `Project.unitypackage`)
- **Listeners:** `ActivationEventHook`, `BinaryRandomComponent`, `CollisionDamage`, `CollisionEventHook` (server-side Layer 9), `DestroyEventHook`, `GunAttachmentEventHook`, `InteractableObjectBinaryStateEventHook`, `InteractableObjectQuestEventHook`, `NPCGlobalEventHook`, `TextChatEventHook` (server-only), `TimerEventHook`, `UseableEventHook`, `UseableGunEventHook`, `VehicleEventHook`, `VehicleGearShiftEventHook`, `VehicleHealthEventHook`, `VehicleTurretEventHook`, `WeatherEventHook` (avoid on dense foliage), `CustomWeatherEventHook`.
- **Instigators:** `AirdropSpawner`, `BarricadeSpawner`, `ClientTextChatMessenger`, `ItemSpawner`, `ServerTextChatMessenger`, `EffectSpawner`, `MobAlertSpawner`, `NPCGlobalEventMessenger`, `VehicleSpawner`.
- **Utilities:** `BarricadeDestroyer`, `FallDamageOverride`, `CraftingTagProvider`, `CraftingTagModifier`, `EngineCurvesComponent`, `MusicAudioSource`, `Repeat`.
