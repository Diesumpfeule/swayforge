"""swayforge lite: runs with only the files it ships, writes theme + layout files and nothing that needs
the full version's helpers."""
import asyncio
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT, fresh_home, sysinfo

LITE = ROOT / "lite"
FULL_ONLY = ("clip watch", "widgets run", " osd ", "mic keep", "gamemode", "livewall", "screensaver", "cliphist")

try:
    import textual  # noqa: F401
    HAVE_TEXTUAL = True
except ImportError:
    HAVE_TEXTUAL = False


def engine_entries() -> list[str]:
    return [l.strip() for l in (LITE / "engine-files.txt").read_text().splitlines()
            if l.strip() and not l.startswith("#")]


def install_copy() -> Path:
    """What lite/install.sh puts into ~/.local/share/swayforge-lite/app."""
    app = Path(tempfile.mkdtemp(prefix="sflite-app-"))
    for e in engine_entries():
        src = ROOT / "swayforge" / e.rstrip("/")
        dst = app / "swayforge" / e.rstrip("/")
        dst.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
    shutil.copytree(LITE / "swayforge_lite", app / "swayforge_lite")
    return app


def run_lite(app: Path, home: Path, *args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ("SWAYSOCK", "WAYLAND_DISPLAY", "XDG_CONFIG_HOME",
                                                            "XDG_DATA_HOME", "PYTHONPATH")}
    env |= {"HOME": str(home), "PYTHONPATH": str(app), "SWAYFORGE_EDITION": "lite"}
    return subprocess.run([sys.executable, "-m", "swayforge_lite", *args], cwd=app, env=env,
                          capture_output=True, text=True, timeout=180)


def next_theme() -> str:
    from swayforge import settings, themes
    ids = list(themes.all_themes())
    return ids[(ids.index(settings.DEFAULTS["theme"]["name"]) + 1) % len(ids)]


def launcher_cmds(text: str) -> set[str]:
    return set(re.findall(r"\.local/bin/(swayforge(?:-lite)?)(?: ([a-z-]+))?", text))


class Shipped(unittest.TestCase):
    def test_runs_with_only_the_shipped_files(self):
        app = install_copy()
        home = fresh_home()
        sway = home / ".config/sway"
        sway.mkdir(parents=True)
        (sway / "config").write_text("set $mod Mod4\nbindsym $mod+p exec pavucontrol\nbar {\n  position top\n}\n")
        r = run_lite(app, home, "apply", "--first", "--no-reload")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        conf = (sway / "config").read_text()
        self.assertIn("swayforge generated", conf)
        # your old config lives on in custom.conf, its bar is left to Waybar
        custom = (sway / "custom.conf").read_text()
        self.assertIn("bindsym $mod+p exec pavucontrol", custom)
        self.assertIn("# [swayforge: Waybar provides the bar] bar {", custom)
        # only lite's own commands, nothing of the full version
        self.assertEqual({c for c in launcher_cmds(conf)},
                         {("swayforge-lite", ""), ("swayforge-lite", "power"), ("swayforge-lite", "theme"),
                          ("swayforge-lite", "layout"), ("swayforge-lite", "session")})
        for word in FULL_ONLY:
            self.assertNotIn(word, conf.replace("swayforge-lite", ""), word)
        bar = (home / ".config/waybar/swayforge.jsonc").read_text()
        self.assertLessEqual({c[1] for c in launcher_cmds(bar)}, {"power", "start"})
        self.assertNotIn("btop", bar)
        # theme files yes, the full version's extras no
        for f in (".config/rofi/themes/swayforge.rasi", ".config/mako/config", ".config/swaylock/config",
                  ".config/kitty/swayforge.conf", ".config/gtk-3.0/swayforge.css", ".config/fastfetch/config.jsonc",
                  ".local/share/swayforge/generated/zshrc.zsh", ".local/share/applications/swayforge-lite.desktop"):
            self.assertTrue((home / f).exists(), f)
        for f in (".config/xdg-desktop-portal-wlr/config", ".config/btop/themes/swayforge.theme", ".config/cava/config",
                  ".config/MangoHud/MangoHud.conf", ".local/share/applications/swayforge-app.desktop",
                  ".local/share/swayforge/generated/boot"):
            self.assertFalse((home / f).exists(), f)
        zsh = (home / ".local/share/swayforge/generated/zshrc.zsh").read_text()
        self.assertIn("alias sf='swayforge-lite'", zsh)
        self.assertNotIn(" hello", zsh)

    def test_theme_and_layout_commands(self):
        app = install_copy()
        home = fresh_home()
        self.assertEqual(run_lite(app, home, "apply", "--no-reload").returncode, 0)
        r = run_lite(app, home, "theme", "--next")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f'name = "{next_theme()}"', (home / ".config/swayforge/settings.toml").read_text())
        r = run_lite(app, home, "layout", "win98")
        self.assertEqual(r.returncode, 0, r.stderr)
        bar = json.loads((home / ".config/waybar/swayforge.jsonc").read_text().split("\n", 1)[1])
        self.assertEqual(bar["custom/start"]["on-click"].rsplit("/", 1)[1], "swayforge-lite start")
        self.assertIn("* win98", run_lite(app, home, "layout", "--list").stdout)
        self.assertIn("swayforge lite", run_lite(app, home, "version").stdout)

    def test_scripts(self):
        for f in ("install.sh", "uninstall.sh"):
            r = subprocess.run(["bash", "-n", str(LITE / f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
        for e in engine_entries():
            self.assertTrue((ROOT / "swayforge" / e.rstrip("/")).exists(), e)


class EveryThemeAndLayout(unittest.TestCase):
    """All 26 themes × 14 layouts in lite mode (in this process, so it's quick)."""

    def setUp(self):
        os.environ["SWAYFORGE_EDITION"] = "lite"
        fresh_home()
        from swayforge import render, settings
        self.render, self.settings = render, settings

    def tearDown(self):
        os.environ.pop("SWAYFORGE_EDITION", None)
        fresh_home()
        importlib.reload(sys.modules["swayforge.render"])

    def test_all(self):
        import copy
        from swayforge import layouts, paths, themes
        self.assertTrue(paths.LITE)
        for tid in themes.all_themes():
            for lay in layouts.LAYOUTS:
                with self.subTest(theme=tid, layout=lay):
                    s = copy.deepcopy(self.settings.DEFAULTS)
                    s["theme"]["name"], s["bar"]["layout"] = tid, lay
                    res = self.render.render_all(s, dry=True, si=sysinfo())
                    self.assertEqual(res.errors, [])
                    ctx = self.render.make_ctx(s, sysinfo())
                    bar = json.dumps(self.render.waybar_config(ctx))
                    self.assertLessEqual({c[1] for c in launcher_cmds(bar)}, {"power", "start"})
                    self.assertNotIn("/swayforge ", bar)

    def test_keys(self):
        lite = {aid: cmd for aid, _l, _k, cmd in self.settings.keybinds(self.settings.DEFAULTS, lite=True)}
        full = {aid for aid, *_ in self.settings.keybinds(self.settings.DEFAULTS)}
        self.assertNotIn("clipboard", lite)
        self.assertNotIn("gamemode", lite)
        self.assertNotIn("{sf}", lite["shot_area"])
        self.assertLess(len(lite), len(full))
        for aid, cmd in lite.items():
            if "{sf}" in cmd:
                self.assertRegex(cmd, r"\{sf\} (power|theme --next|layout --next)$", aid)


@unittest.skipUnless(HAVE_TEXTUAL, "textual not installed")
class LiteTUI(unittest.TestCase):
    def setUp(self):
        os.environ["SWAYFORGE_EDITION"] = "lite"
        fresh_home()
        sys.path.insert(0, str(LITE))

    def tearDown(self):
        sys.path.remove(str(LITE))
        os.environ.pop("SWAYFORGE_EDITION", None)
        fresh_home()
        importlib.reload(sys.modules["swayforge.render"])

    def test_every_tab_and_a_change_each(self):
        from textual.widgets import Select, Switch, TabbedContent
        from swayforge import settings
        from swayforge_lite.app import LiteApp
        applied = []

        async def run():
            app = LiteApp()
            app.action_apply = lambda: applied.append(dict(app.s["theme"]))    # no real apply in a test
            async with app.run_test(size=(130, 42)) as pilot:
                await pilot.pause()
                tabs = app.query_one(TabbedContent)
                for tab in ("tab-layout", "tab-look", "tab-wall", "tab-theme"):
                    tabs.active = tab
                    await pilot.pause()
                app.query_one("#themes").focus()
                await pilot.press("down", "enter")                 # the theme after the current one
                await pilot.pause(1.0)
                self.assertEqual(app.s["theme"]["name"], next_theme())
                tabs.active = "tab-look"
                await pilot.pause()
                sw = app.query_one("#f__look__title_bars", Switch)
                sw.value = not sw.value
                sel = app.query_one("#f__look__border", Select)
                sel.value = 4
                await pilot.pause(1.0)
                self.assertTrue(app.s["look"]["title_bars"])
                self.assertEqual(app.s["look"]["border"], 4)
                await pilot.press("ctrl+l")
                await pilot.pause(1.0)
                self.assertEqual(app.s["bar"]["layout"], "glass")
                self.assertIsNone(app._exception)
            self.assertEqual(settings.load()["look"]["border"], 4)
            self.assertTrue(applied)
        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
