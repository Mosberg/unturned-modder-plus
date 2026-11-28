"""Shared loader for the stdlib tools in `scripts/`, which `um` exposes as pass-through groups.

The scripts stay runnable on their own (`python scripts/<tool>.py ...`, no install, no third-party deps), so
other workspaces can copy one file. `um <group> ...` loads the same file and hands it the rest of the command
line. Lookup order: the `UM_<NAME>_TOOL` environment variable, the clone's `scripts/`, then the copy that the
wheel ships in `um/_ext/` (see `[tool.hatch.build.targets.wheel.force-include]` in pyproject.toml).
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType


def script_path(filename: str) -> Path | None:
    env = os.environ.get(f"UM_{Path(filename).stem.upper()}")
    cands = [Path(env)] if env else []
    here = Path(__file__).resolve()
    cands += [here.parents[1] / "scripts" / filename, here.parent / "_ext" / filename]
    return next((c for c in cands if c.is_file()), None)


def load_script(filename: str) -> ModuleType:
    p = script_path(filename)
    if p is None:
        sys.exit(f"um: {filename} not found (set UM_{Path(filename).stem.upper()}, or run um from a clone)")
    spec = importlib.util.spec_from_file_location(Path(filename).stem, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


# group -> (script filename, docstring); filled by register_passthrough, read by um.cli before argparse runs
PASSTHROUGH: dict[str, tuple[str, str]] = {}


def run_passthrough(group: str, rest: list[str]) -> None:
    filename, doc = PASSTHROUGH[group]
    tool = load_script(filename)
    if not rest or rest[0] in ("-h", "--help"):
        print(doc)
        tool.build_parser().print_help()
        sys.exit(0 if rest else 1)
    sys.exit(tool.main(rest))


def register_passthrough(sub, group: str, filename: str, help_: str, doc: str) -> None:
    """Add `um <group> ...`, which forwards everything after the group name to `filename`'s main().

    um.cli hands these groups their argv before argparse parses it: argparse.REMAINDER would reject a leading
    option such as `--help` or `--base-url`."""
    PASSTHROUGH[group] = (filename, doc)

    def run(args) -> None:
        run_passthrough(group, list(args.rest or []))

    p = sub.add_parser(group, help=help_, description=doc, formatter_class=argparse.RawDescriptionHelpFormatter,
                       add_help=False)
    p.add_argument("rest", nargs=argparse.REMAINDER)
    p.set_defaults(func=run)
