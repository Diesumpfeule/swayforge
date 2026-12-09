"""One click from Sway to Hyprland: hyprforge takes over, Sway goes.

Stage 1 – `swayforge switch-hyprland` (inside Sway, in a terminal). Nothing is removed here:
  Hyprland from the COPR nett00n/hyprland, hyprforge from GitHub (it takes your settings, own themes,
  layouts, app selection and the shortcuts from ~/.config/sway/custom.conf along), the login screen
  starts Hyprland from now on.
Stage 2 – `swayforge switch-hyprland --finish`, opened by hyprforge at your first Hyprland login, so it
  only runs once Hyprland really works: removes the Sway packages (dry run first – it stops if anything
  that isn't part of Sway would go with them), packs the Sway and swayforge configs into one archive,
  then removes swayforge itself.
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import tarfile
import time
from pathlib import Path

from . import paths
from .system import run

COPR = "nett00n/hyprland"
REPO = "https://github.com/Diesumpfeule/hyprforge.git"
MIN_FEDORA = 43                                    # the COPR builds Hyprland 0.57 for 43 and newer
# just enough for Hyprland to start – hyprforge's own installer adds the rest
HYPR_BASE = ["hyprland", "hyprlock", "hypridle", "hyprpaper", "xdg-desktop-portal-hyprland", "hyprpolkitagent"]

HF_DATA = paths.XDG_DATA / "hyprforge"
HF_SRC = HF_DATA / "src"
HF_BIN = paths.HOME / ".local/bin/hyprforge"
FINISH_MARK = HF_DATA / "finish-switch"            # hyprforge's session sees it → opens stage 2

# what "Sway" is on Fedora (spin and package installs)
SWAY_PACKAGES = ["sway", "swayfx", "sway-config-fedora", "sway-config-upstream", "sway-config-minimal",
                 "sway-systemd", "swaybg", "swayidle", "swaylock", "swaylock-effects", "xdg-desktop-portal-wlr"]
# a package that needs one of them may go along only if it is part of Sway too
FAMILY = re.compile(r"^(sway|swayfx|sway-[a-z0-9-]+|swaybg|swayidle|swaylock(-[a-z0-9-]+)?|xdg-desktop-portal-wlr)$")
# never, whatever the dry run says (hyprforge and your desktop need them)
PROTECTED = re.compile(r"^(hypr.*|xdg-desktop-portal(-hyprland|-gtk)?|waybar|rofi.*|mako|kitty.*|foot|alacritty|"
                       r"pipewire.*|wireplumber|NetworkManager.*|greetd.*|tuigreet|sddm.*|grim|slurp|"
                       r"wl-clipboard|polkit.*|fedora-release.*|systemd.*|dnf.*|rpm.*|kernel.*)$")

# the Sway side of your home folder: packed into the archive, then removed
SWAY_CONFIGS = [paths.XDG_CONFIG / p for p in (
    "sway", "swayforge", "swaylock", "swayidle", "xdg-desktop-portal-wlr", "xdg-desktop-portal/sway-portals.conf",
    "environment.d/90-swayforge.conf")]
SWAYFORGE_KEEP = [paths.STATE_DIR / "backups", paths.STATE_DIR / "history"]     # into the archive too
SWAYFORGE_FILES = [paths.HOME / ".local/bin" / n for n in ("swayforge", "swayforge-cs2-watcher")] + [
    paths.XDG_DATA / "applications" / n for n in ("swayforge-app.desktop", "swayforge-studio.desktop")]
SCAN_UNITS = ("swayforge-scan.timer", "swayforge-scan.service")


def _q(p: Path | str) -> str:
    return shlex.quote(str(p))


# ── stage 1 ───────────────────────────────────────────────────────────
def prepare_script(launcher: str) -> str:
    """Bash for stage 1. Every step that fails stops it – Sway is never touched here."""
    finish = f"{launcher} switch-hyprland --finish"
    login = paths.XDG_DATA / "hyprforge/generated/boot/apply-login.sh"
    return f"""
set -u
say() {{ printf '\\n\\033[1m── %s\\033[0m\\n' "$*"; }}
die() {{ printf '\\n\\033[1;31m✗ %s\\033[0m\\n' "$*"; echo "Sway is untouched – you can keep working as before."; exit 1; }}
. /etc/os-release
[ "${{VERSION_ID%%.*}}" -ge {MIN_FEDORA} ] 2>/dev/null || die "Hyprland 0.57 needs Fedora {MIN_FEDORA} or newer (this is ${{VERSION_ID:-?}})."
sudo -v || die "No admin rights."
( while true; do sudo -n -v 2>/dev/null; sleep 50; done ) & KEEP=$!
trap 'kill $KEEP 2>/dev/null || true' EXIT

say "1/5  Hyprland (COPR {COPR})"
sudo dnf copr enable -y {COPR} || die "Could not enable the COPR {COPR}."
sudo dnf install -y {' '.join(HYPR_BASE)} || die "Installing Hyprland failed."

say "2/5  hyprforge from GitHub"
if [ -d {_q(HF_SRC)}/.git ]; then
  git -C {_q(HF_SRC)} pull --ff-only -q || die "Could not update {HF_SRC} (own changes in it?)."
else
  mkdir -p {_q(HF_SRC.parent)} && git clone -q {REPO} {_q(HF_SRC)} || die "Could not download hyprforge (offline?)."
fi

say "3/5  hyprforge installs and takes your swayforge settings along"
bash {_q(HF_SRC)}/install.sh --yes </dev/null || die "hyprforge's installer stopped – run it again later: bash {HF_SRC}/install.sh"
{_q(HF_BIN)} migrate-swayforge || die "Taking the settings along failed."

say "4/5  Login screen → Hyprland"
if systemctl is-enabled greetd >/dev/null 2>&1; then
  if grep -qi hypr /etc/greetd/config.toml 2>/dev/null; then echo "greetd already starts Hyprland."
  else bash {_q(login)} || die "Could not point the login screen to Hyprland."; fi
elif systemctl is-enabled sddm >/dev/null 2>&1; then
  S=$(ls /usr/share/wayland-sessions/hyprland.desktop 2>/dev/null || ls /usr/share/wayland-sessions/hyprland*.desktop 2>/dev/null | head -1)
  if [ -n "$S" ] && sudo test -f /var/lib/sddm/state.conf; then
    if sudo grep -q '^Session=' /var/lib/sddm/state.conf; then sudo sed -i "s|^Session=.*|Session=$S|" /var/lib/sddm/state.conf
    else printf '[Last]\\nSession=%s\\n' "$S" | sudo tee -a /var/lib/sddm/state.conf >/dev/null; fi
    echo "SDDM preselects Hyprland."
  else
    echo "SDDM: pick “Hyprland” in the session menu at the login screen once – SDDM remembers it."
  fi
else
  echo "Pick “Hyprland” at your login screen."
fi

say "5/5  Sway goes after your first Hyprland login"
mkdir -p {_q(FINISH_MARK.parent)} && echo {_q(finish)} > {_q(FINISH_MARK)}
cat <<'EOT'

✓ Ready. Log in to Hyprland. A terminal opens there and removes Sway – after a dry run, and only
  if Hyprland works (you are in it by then). If Hyprland doesn't start, pick Sway at the login
  screen: nothing has been removed.
EOT
read -rp "Log out now? [Y/n] " a
case "$a" in n*|N*) echo "Log out whenever you like (Super+Shift+E).";; *) swaymsg exit;; esac
"""


def prepare(launcher: str, yes: bool = False) -> int:
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        print("You're in Hyprland already – removing Sway is: swayforge switch-hyprland --finish")
        return 1
    print(__doc__.split("\n\n", 1)[1].strip())
    if not yes:
        try:
            a = input("\nSwitch to Hyprland now? [Y/n] ").strip().lower()
        except EOFError:
            a = "n"
        if a.startswith("n"):
            print("Nothing changed.")
            return 0
    return subprocess.call(["bash", "-c", prepare_script(launcher)])


# ── stage 2 ───────────────────────────────────────────────────────────
def installed(names: list[str]) -> list[str]:
    return [n for n in names if run(["rpm", "-q", n]).returncode == 0]


def _name(nevra: str) -> str:
    r = run(["rpm", "-q", "--qf", "%{NAME}", nevra])
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else re.sub(r"-[^-]+-[^-]+$", "", nevra)


def plan_removal(pkgs: list[str]) -> tuple[list[str], list[str]]:
    """(packages to remove, blockers). A dry run (`rpm -e --test`) shows what else needs them; that may
    go along only if it is part of Sway itself. Blockers non-empty → remove nothing."""
    want = set(pkgs)
    for _ in range(12):
        bad = sorted(p for p in want if PROTECTED.match(p))
        if bad:
            return sorted(want), bad
        if not want:
            return [], []
        r = run(["sudo", "rpm", "-e", "--test", *sorted(want)])
        if r.returncode == 0:
            return sorted(want), []
        needed = {_name(n) for n in re.findall(r"is needed by \(installed\) (\S+)", r.stdout + r.stderr)} - want
        if not needed:
            return sorted(want), [f"dry run failed: {(r.stderr or r.stdout).strip()[:300]}"]
        bad = sorted(n for n in needed if not FAMILY.match(n) or PROTECTED.match(n))
        if bad:
            return sorted(want), bad
        want |= needed
    return sorted(want), ["dry run did not settle"]


def login_problem() -> str:
    """'' when the login screen won't need Sway any more."""
    if run(["systemctl", "is-enabled", "greetd"]).returncode == 0:
        try:
            cfg = Path("/etc/greetd/config.toml").read_text(errors="replace")
        except OSError:
            return ""
        if "sway" in cfg.lower() and "hypr" not in cfg.lower():
            return "the login screen (greetd) still starts Sway – run: hyprforge login"
    return ""


def archive_configs(dest_dir: Path) -> Path | None:
    items = [p for p in SWAY_CONFIGS + SWAYFORGE_KEEP if p.exists()]
    if not items:
        return None
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"sway-and-swayforge-{time.strftime('%Y%m%d-%H%M%S')}.tar.gz"
    with tarfile.open(dest, "w:gz") as tar:
        for p in items:
            tar.add(p, arcname=str(p.relative_to(paths.HOME)))
    return dest


def remove_swayforge_files() -> list[str]:
    gone = []
    unit_dir = paths.XDG_CONFIG / "systemd/user"
    if any((unit_dir / u).exists() for u in SCAN_UNITS):
        run(["systemctl", "--user", "disable", "--now", SCAN_UNITS[0]])
    for p in SWAY_CONFIGS + SWAYFORGE_FILES + [unit_dir / u for u in SCAN_UNITS] + [paths.STATE_DIR]:
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists() or p.is_symlink():
            p.unlink(missing_ok=True)
        else:
            continue
        gone.append(str(p).replace(str(paths.HOME), "~", 1))
    run(["systemctl", "--user", "daemon-reload"])
    return gone


def finish() -> int:
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        print("This step runs inside Hyprland – log in to Hyprland first. Sway stays until then.")
        return 1
    if not HF_BIN.exists():
        print(f"hyprforge is not installed ({HF_BIN} missing) – Sway stays. Run: swayforge switch-hyprland")
        return 1
    print("Removing Sway – you are in Hyprland, so it works.\n")
    problem = login_problem()
    if problem:
        print(f"✗ Not yet: {problem}. Sway stays.")
        return 1
    if subprocess.call(["sudo", "-v"]) != 0:
        print("✗ No admin rights – Sway stays. Again later: swayforge switch-hyprland --finish")
        return 1
    if installed(["sddm-wayland-sway"]):
        print("── SDDM's login screen runs on Sway – switching it to its own small compositor (Weston)")
        if subprocess.call(["sudo", "dnf", "swap", "-y", "sddm-wayland-sway", "sddm-wayland-generic"]) != 0:
            print("✗ Could not switch SDDM's greeter – Sway stays (removing it would break the login screen).")
            return 1
    pkgs = installed(SWAY_PACKAGES)
    removal, blockers = plan_removal(pkgs)
    if blockers:
        print("✗ Removing Sway would also remove: " + ", ".join(blockers))
        print("  That's more than Sway, so nothing was removed. Remove Sway by hand if you're sure:")
        print("  sudo dnf remove " + " ".join(removal))
        return 1
    if removal:
        print("── Removing: " + " ".join(removal))
        rc = subprocess.call(["sudo", "dnf", "remove", "-y", "--setopt=clean_requirements_on_remove=False", *removal])
        if rc != 0:
            print("✗ dnf could not remove Sway – nothing else was changed. The messages above say why.")
            return 1
    else:
        print("── No Sway packages installed.")
    print("── Packing your Sway and swayforge configs into one archive")
    dest = archive_configs(HF_DATA / "backups")
    if dest:
        print(f"   {dest}")
    gone = remove_swayforge_files()
    FINISH_MARK.unlink(missing_ok=True)
    print("── Removed: " + (", ".join(gone) if gone else "nothing left"))
    print("\n✓ Sway is gone, hyprforge runs your desktop. Settings: Super+I · app: Super+Ctrl+I.")
    print("  Libraries nothing needs any more: `sudo dnf autoremove` shows them (check the list first).")
    return 0
