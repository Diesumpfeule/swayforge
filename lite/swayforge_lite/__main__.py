"""swayforge lite – themes and layouts for Fedora Sway, nothing else.

  swayforge-lite                     the settings app (terminal)
  swayforge-lite apply               write all theme files again and reload Sway
  swayforge-lite theme NAME          switch theme   (--next, --list)
  swayforge-lite layout NAME         switch layout  (--next, --list)
  swayforge-lite update              newest version from GitHub
  swayforge-lite version
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

os.environ["SWAYFORGE_EDITION"] = "lite"     # before swayforge.paths is imported (see paths.LITE)

from swayforge import paths, render, settings  # noqa: E402
from swayforge.system import have, run  # noqa: E402

from . import __version__  # noqa: E402

REPO = "https://github.com/Diesumpfeule/swayforge.git"
APP = Path(__file__).resolve().parent.parent          # ~/.local/share/swayforge-lite/app when installed


def keyboard_from_system() -> tuple[str, str]:
    """(layout, variant) the system uses (localectl), e.g. ('ch', 'de_nodeadkeys')."""
    if not have("localectl"):
        return "", ""
    out = run(["localectl", "status"]).stdout
    found = {}
    for line in out.splitlines():
        key, _, val = line.partition(":")
        found[key.strip()] = val.strip()
    return found.get("X11 Layout", ""), found.get("X11 Variant", "")


def first_run() -> list[str]:
    """First install: your keyboard layout, and your own Sway config lives on in custom.conf."""
    notes = []
    s = settings.load()
    layout, variant = keyboard_from_system()
    if layout and not paths.SETTINGS_FILE.exists():
        s["input"]["kb_layout"], s["input"]["kb_variant"] = layout, variant
        notes.append(f"Keyboard layout: {layout}{' ' + variant if variant else ''} (from your system)")
    settings.save(s)
    conf = paths.XDG_CONFIG / "sway/config"
    if conf.is_file() and not render.has_mark(conf.read_text(errors="replace")) and not paths.SWAY_CUSTOM.exists():
        from swayforge.importer import import_sway_config
        try:
            notes.append("Your Sway config → ~/.config/sway/custom.conf: " + import_sway_config(conf))
        except ValueError as e:
            notes.append(f"Your Sway config was not taken over ({e}) – it is kept in the backups")
    return notes


def apply(live: bool = True) -> int:
    res = render.apply(settings.load(), live=live)
    print(f"{len(res.written)} files written")
    for n in res.notes:
        print(n)
    if res.backup_dir:
        print(f"Old files backed up to {res.backup_dir}")
    for e in res.errors:
        print(e, file=sys.stderr)
    return 1 if res.errors else 0


def update() -> int:
    info = {}
    try:
        info = json.loads((APP / "version.json").read_text())
    except (OSError, ValueError):
        pass
    src = Path(info.get("source", ""))
    if not ((src / ".git").is_dir() and (src / "lite/install.sh").is_file()):
        src = paths.XDG_DATA / "swayforge-lite/src"
    if (src / ".git").is_dir():
        r = subprocess.call(["git", "-C", str(src), "pull", "--ff-only", "-q"])
    else:
        src.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.call(["git", "clone", "-q", "--depth=1", REPO, str(src)])
    if r != 0:
        print("Could not get the newest version (offline, or own changes in the folder?)", file=sys.stderr)
        return 1
    return subprocess.call(["bash", str(src / "lite/install.sh"), "--update"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="swayforge-lite", description="Themes and layouts for Fedora Sway",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("settings", help="the settings app (the default)")
    p.add_argument("--page", default="")
    p = sub.add_parser("apply", help="write all theme files again and reload Sway")
    p.add_argument("--first", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--no-reload", action="store_true", help="only write the files")
    for name in ("theme", "layout"):
        p = sub.add_parser(name, help=f"switch {name}")
        p.add_argument("name", nargs="?")
        p.add_argument("--next", action="store_true")
        p.add_argument("--list", action="store_true")
    sub.add_parser("update", help="newest version from GitHub")
    sub.add_parser("version")
    # called by the generated Sway config and Waybar
    sub.add_parser("session", help=argparse.SUPPRESS)
    sub.add_parser("power", help=argparse.SUPPRESS)
    sub.add_parser("start", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)

    if a.cmd in (None, "settings"):
        from .app import LiteApp
        LiteApp().run()
        return 0
    if a.cmd == "apply":
        if a.first:
            for n in first_run():
                print(n)
        return apply(live=not a.no_reload)
    if a.cmd in ("theme", "layout"):
        from swayforge import tools
        fn = tools.theme_cmd if a.cmd == "theme" else tools.layout_cmd
        return fn(a.name, a.next, a.list)
    if a.cmd == "update":
        return update()
    if a.cmd == "version":
        print(f"swayforge lite {__version__}")
        return 0
    if a.cmd == "session":
        render.session()
        return 0
    if a.cmd in ("power", "start"):
        from swayforge import tools
        getattr(tools, a.cmd)()
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
