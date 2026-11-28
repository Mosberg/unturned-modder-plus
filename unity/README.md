# unity

Unity editor code for the U3-SDK (Unity `2022.3.62f3`).

| File | What |
|---|---|
| [`Editor/UnturnedModderBridge.cs`](Editor/UnturnedModderBridge.cs) | **Window > Unturned > Unturned Modder**: preflight, Item/Animal prefab setup, Animal validation, texture fix-up, masterbundle build (menu and batch mode) |

Install: copy it to `<project>/Assets/Editor/`. In a U3-SDK clone add it to `.git/info/exclude`; in a
Workshop project also copy Unturned's `ProjectSettings/TagManager.asset` so layers and tags match the game.
