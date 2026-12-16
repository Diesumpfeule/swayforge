#!/usr/bin/env bash
# Removes swayforge lite itself. Your settings (~/.config/swayforge) and the generated configs stay,
# so your desktop keeps its look; packages, fonts and the shell are left as they are.
set -euo pipefail
rm -rf "$HOME/.local/share/swayforge-lite" "$HOME/.local/bin/swayforge-lite" \
       "${XDG_DATA_HOME:-$HOME/.local/share}/applications/swayforge-lite.desktop"
echo "swayforge lite removed. Your theme files stay; ~/.config/swayforge has your settings."
