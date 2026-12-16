#!/usr/bin/env bash
# swayforge lite – themes and layouts for Fedora Sway, nothing else.
#
#   ./install.sh            install: missing base packages, fonts, prompt, then apply the theme
#   ./install.sh --update   copy the new version + apply (no package check) – `swayforge-lite update`
#   ./install.sh --force    install even though full swayforge is installed
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$HERE")"
APP="$HOME/.local/share/swayforge-lite/app"
BIN="$HOME/.local/bin/swayforge-lite"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
SETTINGS="${XDG_CONFIG_HOME:-$HOME/.config}/swayforge/settings.toml"

bold() { printf '\033[1m%s\033[0m\n' "$*"; }
fail() { printf '\033[1;31m%s\033[0m\n' "$*" >&2; exit 1; }

UPDATE=0
FORCE=0
for a in "$@"; do
  case "$a" in
    --update) UPDATE=1 ;;
    --force) FORCE=1 ;;
    *) fail "Unknown option: $a" ;;
  esac
done

[ "$(id -u)" -ne 0 ] || fail "Please run as your normal user (not with sudo) – sudo is asked for when needed."
. /etc/os-release
[ "${ID:-}" = fedora ] || fail "swayforge lite is built for Fedora (found: ${PRETTY_NAME:-?})."
[ "${VERSION_ID%%.*}" -ge 41 ] 2>/dev/null || fail "Fedora 41 or newer is required."
[ -d "$REPO/swayforge/templates" ] || fail "Run this from the swayforge repository (lite/install.sh)."
if [ -x "$HOME/.local/bin/swayforge" ] && [ "$FORCE" -eq 0 ]; then
  fail "Full swayforge is installed – it already does everything lite does (both write the same files).
Keep using it, or remove it first (rm ~/.local/bin/swayforge), or install anyway with --force."
fi

FIRST=0
[ -f "$SETTINGS" ] || FIRST=1

if [ "$UPDATE" -eq 0 ]; then
  # Only what's missing: the desktop basics the themes style, fonts and the prompt
  PKGS=(sway swaybg swayidle swaylock waybar rofi mako libnotify grim slurp wl-clipboard
        brightnessctl playerctl pavucontrol network-manager-applet NetworkManager-tui lxqt-policykit
        papirus-icon-theme adw-gtk3-theme librsvg2-tools jetbrains-mono-fonts-all google-noto-emoji-fonts
        fontconfig zsh zsh-autosuggestions zsh-syntax-highlighting fastfetch kitty
        git curl tar xz python3 python3-textual python3-jinja2)
  MISSING=()
  for p in "${PKGS[@]}"; do rpm -q "$p" >/dev/null 2>&1 || MISSING+=("$p"); done
  if [ ${#MISSING[@]} -gt 0 ]; then
    bold "Installing what's missing (${#MISSING[@]}): ${MISSING[*]}"
    sudo dnf install -y --skip-unavailable "${MISSING[@]}"
  else
    bold "All base packages are there."
  fi

  bold "Nerd Fonts (icons in the bar) …"
  for f in JetBrainsMono:JetBrainsMonoNerd Terminus:TerminessNerd; do
    d="$DATA/fonts/${f#*:}"
    mkdir -p "$d"
    if [ -z "$(ls -A "$d" 2>/dev/null)" ]; then
      curl -fsSL "https://github.com/ryanoasis/nerd-fonts/releases/latest/download/${f%%:*}.tar.xz" | tar -xJ -C "$d" \
        || echo "  could not download ${f%%:*} – the bar shows boxes instead of icons until it's there"
    fi
  done
  fc-cache -f >/dev/null 2>&1 || true

  bold "Spaceship prompt …"
  SP="$DATA/swayforge/spaceship"
  if [ -d "$SP/.git" ]; then git -C "$SP" pull -q --ff-only || true
  else git clone -q --depth=1 https://github.com/spaceship-prompt/spaceship-prompt.git "$SP" || echo "  could not download Spaceship – a simple prompt is used"; fi
  if [ "$(getent passwd "$USER" | cut -d: -f7)" != /usr/bin/zsh ] && [ -x /usr/bin/zsh ]; then
    bold "zsh becomes your shell (the prompt is themed there) …"
    sudo usermod -s /usr/bin/zsh "$USER" || echo "  could not change the shell – run: chsh -s /usr/bin/zsh"
  fi
fi

bold "Copying swayforge lite to $APP …"
NEW="$APP.new"
rm -rf "$NEW"
mkdir -p "$NEW/swayforge" "$(dirname "$BIN")"
while IFS= read -r entry; do
  case "$entry" in ''|'#'*) continue ;; esac
  mkdir -p "$NEW/swayforge/$(dirname "$entry")"
  cp -r "$REPO/swayforge/${entry%/}" "$NEW/swayforge/$(dirname "$entry")/" || fail "Copying $entry failed – the installed version is unchanged."
done < "$HERE/engine-files.txt"
cp -r "$HERE/swayforge_lite" "$NEW/" || fail "Copying failed – the installed version is unchanged."
find "$NEW" -name __pycache__ -prune -exec rm -rf {} +
python3 -m compileall -q "$NEW" >/dev/null || { rm -rf "$NEW"; fail "The new version has a syntax error – the installed version is unchanged."; }
commit="$(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo unknown)"
printf '{"commit": "%s", "date": "%s", "source": "%s"}\n' "$commit" "$(date -Iseconds)" "$REPO" > "$NEW/version.json"
rm -rf "$APP.old"
[ -d "$APP" ] && mv "$APP" "$APP.old"
mv "$NEW" "$APP"
rm -rf "$APP.old"

cat > "$BIN" <<EOF
#!/bin/sh
# swayforge lite launcher
export SWAYFORGE_EDITION=lite
export PYTHONPATH="$APP\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m swayforge_lite "\$@"
EOF
chmod +x "$BIN"

bold "Applying the theme …"
if [ "$FIRST" -eq 1 ]; then "$BIN" apply --first; else "$BIN" apply; fi || fail "Applying failed – see above."

bold "Done."
echo "  swayforge-lite            settings app (Super+I)"
echo "  Super+Shift+T / +B        next theme / next layout"
echo "  ~/.config/sway/custom.conf  your own Sway lines (loaded last)"
[ "$FIRST" -eq 1 ] && echo "  Log out and back in once (new shell, fonts)."
exit 0
