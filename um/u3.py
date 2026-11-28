"""Unturned / U3-SDK: check the machine, scaffold, validate, bundle-check, install, launch offline, read the log.

  um u3 doctor --sdk-dir ../U3-SDK                 Steam, Unturned, Unity 2022.3.62f3, U3-SDK, Blender, loaders
  um u3 init --out MyMod --bundle-name my_mod --with-animal
  um u3 ids --type Animal --count 5 --scan MyMod   free IDs + fresh GUIDs, checked against vanilla
  um u3 validate --dir MyMod --vanilla             .dat/.asset lint
  um u3 bundle MyMod/my_mod.masterbundle --check MyMod   (needs UnityPy: uv run --with UnityPy ...)
  um u3 install --dir MyMod                        -> <Unturned>/Sandbox/MyMod
  um u3 launch --mode offline --windowed 1280x720 --exec   never Unturned_BE.exe
  um u3 log --mod MyMod                            errors and warnings from Logs/Client.log

Everything after `um u3` is passed to scripts/u3_sdk_tool.py (stdlib only), which also runs on its own.
The workflow around it is the unturned-u3-sdk skill.
"""
from __future__ import annotations

from um._scripts import register_passthrough


def register(sub):
    register_passthrough(sub, "u3", "u3_sdk_tool.py", "Unturned U3-SDK: doctor, init, ids, validate, bundle, install, launch, log",
                         __doc__)
