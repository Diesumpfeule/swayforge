"""Switch to Hyprland: stage 1 never removes anything, stage 2 removes only Sway (dry run first)."""
import os
import subprocess
import tarfile
import unittest
from unittest import mock

from helpers import fresh_home


def cp(rc=0, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


class Plan(unittest.TestCase):
    def setUp(self):
        fresh_home()
        from swayforge import switch
        self.sw = switch

    def fake_rpm(self, needs: dict[str, list[str]]):
        """needs: package → installed NEVRAs that require it."""
        def run(cmd, **kw):
            if cmd[:3] == ["sudo", "rpm", "-e"]:
                want = cmd[4:]
                lines = [f"\tx is needed by (installed) {n}" for p in want for n in needs.get(p, [])
                         if n.rsplit("-", 2)[0] not in want]
                return cp(1 if lines else 0, "", "error: Failed dependencies:\n" + "\n".join(lines) if lines else "")
            if cmd[:3] == ["rpm", "-q", "--qf"]:
                return cp(0, cmd[4].rsplit("-", 2)[0])
            return cp(0)
        return mock.patch.object(self.sw, "run", run)

    def test_sway_family_goes_along(self):
        with self.fake_rpm({"sway": ["sway-systemd-0.4-1.fc43.noarch", "sway-config-fedora-43-1.fc43.noarch"]}):
            pkgs, bad = self.sw.plan_removal(["sway", "swaybg"])
        self.assertEqual(bad, [])
        self.assertEqual(pkgs, ["sway", "sway-config-fedora", "sway-systemd", "swaybg"])

    def test_anything_else_blocks(self):
        with self.fake_rpm({"sway": ["sddm-wayland-sway-0.21-6.fc43.noarch"]}):
            pkgs, bad = self.sw.plan_removal(["sway"])
        self.assertEqual(bad, ["sddm-wayland-sway"])
        with self.fake_rpm({"xdg-desktop-portal-wlr": ["waybar-0.16-1.fc43.x86_64"]}):
            self.assertEqual(self.sw.plan_removal(["xdg-desktop-portal-wlr"])[1], ["waybar"])

    def test_protected_never(self):
        self.assertEqual(self.sw.plan_removal(["sway", "waybar"])[1], ["waybar"])
        for p in ("hyprland", "xdg-desktop-portal-hyprland", "rofi-wayland", "pipewire", "greetd", "fedora-release-sway"):
            self.assertTrue(self.sw.PROTECTED.match(p), p)
        for p in self.sw.SWAY_PACKAGES:
            self.assertTrue(self.sw.FAMILY.match(p), p)
            self.assertFalse(self.sw.PROTECTED.match(p), p)
        for p in ("swappy", "swayimg", "swaync"):
            self.assertFalse(self.sw.FAMILY.match(p), p)


class Stages(unittest.TestCase):
    def test_prepare_script_is_valid_bash_and_removes_nothing(self):
        fresh_home()
        from swayforge import switch
        s = switch.prepare_script("/home/x/.local/bin/swayforge")
        r = subprocess.run(["bash", "-n"], input=s, text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("dnf remove", s)
        self.assertIn("copr enable -y nett00n/hyprland", s)
        self.assertIn("migrate-swayforge", s)
        self.assertIn("switch-hyprland --finish", s)

    def test_finish_only_inside_hyprland(self):
        fresh_home()
        from swayforge import switch
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("HYPRLAND_INSTANCE_SIGNATURE", None)
            with mock.patch.object(switch.subprocess, "call") as call:
                self.assertEqual(switch.finish(), 1)
                call.assert_not_called()
        with mock.patch.dict(os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "x"}), \
             mock.patch.object(switch.subprocess, "call") as call:
            self.assertEqual(switch.finish(), 1)                  # hyprforge not installed
            call.assert_not_called()

    def test_prepare_refuses_inside_hyprland(self):
        fresh_home()
        from swayforge import switch
        with mock.patch.dict(os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "x"}), \
             mock.patch.object(switch.subprocess, "call") as call:
            self.assertEqual(switch.prepare("/x/swayforge", yes=True), 1)
            call.assert_not_called()

    def test_archive_then_cleanup(self):
        home = fresh_home()
        from swayforge import paths, switch
        (home / ".config/sway").mkdir(parents=True)
        (home / ".config/sway/custom.conf").write_text("bindsym $mod+p exec x\n")
        (paths.STATE_DIR / "backups/1").mkdir(parents=True)
        (paths.STATE_DIR / "backups/1/f").write_text("old")
        (paths.STATE_DIR / "app").mkdir(parents=True)
        (home / ".local/bin").mkdir(parents=True)
        (home / ".local/bin/swayforge").write_text("#!/bin/sh\n")
        (home / ".local/bin/hyprforge").write_text("#!/bin/sh\n")
        (home / ".config/hyprforge").mkdir(parents=True)
        dest = switch.archive_configs(home / ".local/share/hyprforge/backups")
        with tarfile.open(dest) as tar:
            names = tar.getnames()
        self.assertIn(".config/sway/custom.conf", names)
        self.assertIn(".local/share/swayforge/backups/1/f", names)
        self.assertNotIn(".local/share/swayforge/app", names)
        with mock.patch.object(switch, "run", lambda *a, **k: cp()):
            gone = switch.remove_swayforge_files()
        self.assertFalse((home / ".config/sway").exists())
        self.assertFalse(paths.STATE_DIR.exists())
        self.assertFalse((home / ".local/bin/swayforge").exists())
        self.assertTrue((home / ".local/bin/hyprforge").exists())        # hyprforge's things stay
        self.assertTrue((home / ".config/hyprforge").exists())
        self.assertTrue(dest.exists())
        self.assertIn("~/.config/sway", gone)


if __name__ == "__main__":
    unittest.main()
