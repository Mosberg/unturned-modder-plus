# Examples

Complete, worked mods for other games, inherited from upstream. None of them is about Unturned; they are kept
as references for routes and techniques that carry over (proxy DLLs, passthrough rendering, fal-generated art
cut into engine formats, data mods, read-only dashboards). Each folder has its own README with the versions it
was tested on, build steps and gotchas.

| Example | Game | Route | What it shows |
|---|---|---|---|
| [`aoe2-de-civ`](aoe2-de-civ/) | Age of Empires II: DE | data mod (genieutils-py) | A full new civilization with fal-generated art rendered into the game's sprite format |
| [`cities-skylines-city-dashboard`](cities-skylines-city-dashboard/) | Cities: Skylines | managed mod (`IUserMod`, read-only) | A live city dashboard served on `127.0.0.1` while the game runs |
| [`collapse-collapsefix`](collapse-collapsefix/) | Collapse (2008) | proxy DLL (`dinput8.dll`) | Crash, memory and display fixes for an old game on modern Windows |
| [`metro2033-m2033fix`](metro2033-m2033fix/) | Metro 2033 (2010) | proxy DLL (`dinput8.dll`) | A 26 KB fix for a vanilla crash shortly after start |
| [`mindustry-homing`](mindustry-homing/) | Mindustry | JSON/JavaScript content mod | A single-player lab comparing homing bullet types |
| [`minecraft-gta5-passthrough`](minecraft-gta5-passthrough/) | Minecraft Java + GTA V | passthrough | Real Minecraft drawn into GTA V, with shared camera and collision |
| [`minecraft-outerwilds-passthrough`](minecraft-outerwilds-passthrough/) | Minecraft Java + Outer Wilds | passthrough | Minecraft's picture painted on a depth-tested surface in the Outer Wilds world |
| [`outer-wilds-portal-gun`](outer-wilds-portal-gun/) | Outer Wilds | loader mod (OWML) | A portal gun with see-through portals that keep momentum |
| [`shadow-of-war-offline-mode`](shadow-of-war-offline-mode/) | Middle-earth: Shadow of War | proxy DLL (`winhttp.dll`) | Offline mode that keeps the Garrison working locally |
| [`terraria-tmodloader`](terraria-tmodloader/) | Terraria | loader API (tModLoader) | Five weapons, three enemies and a boss with fal-generated sprites cut by `um sprite` |
| [`twau-gmod-sandbox`](twau-gmod-sandbox/) | The Wolf Among Us | native hook into the game's Lua VM | Freeze the story and play the scene in first person with Garry's Mod-style tools |

For Unturned, start with the `unturned-u3-sdk` skill and [`../knowledge/games/unturned/`](../knowledge/games/unturned/)
instead.
