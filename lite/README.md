# swayforge lite

> **Proof of concept, written by Claude (AI). No warranty – use at your own risk.**

Just the looks of [swayforge](../README.md): **26 colour themes × 14 layouts** for Fedora Sway, picked in a
small terminal app – and nothing else. No app catalogue, no desktop widgets, no clipboard history, sounds,
screensaver, gaming mode or other helpers running in the background.

The themes, layouts and config templates are the very same files as the full version's (lite ships a
part of `swayforge/`, listed in `engine-files.txt`), so both always look identical.

## What it themes

| | |
|---|---|
| Sway | window borders and colours, gaps, title bars, wallpaper (generated per theme, or your own picture) |
| Waybar | the whole layout – Modern, Glass, Classic 98, Luna XP, Glass 7, Modern 11, Dread, Wired, Cathedral, Metalheart, Minimal, Sidebar, Touch, Solid, and layouts you made in the full app |
| Rofi | launcher and power menu in the layout's look |
| Terminal | kitty and Alacritty colours, zsh with the Spaceship prompt, fastfetch with the theme's ASCII art |
| Apps | GTK 3/4 colours, icons and font, mako notifications, swaylock |

## Install

```bash
git clone https://github.com/Diesumpfeule/swayforge.git
cd swayforge/lite
./install.sh
```

It installs only what's missing of the basics it styles (Sway, Waybar, Rofi, mako, swaylock, kitty, zsh,
fastfetch, fonts – one `dnf install`), the Nerd Fonts for the bar icons and the Spaceship prompt, makes zsh
your shell, then applies the default theme. Your keyboard layout is taken from the system. Log out and back
in once.

An existing `~/.config/sway/config` is backed up, and its shortcuts, rules and autostarts are taken over
into `~/.config/sway/custom.conf` (the parts the theme manages are commented out there).

If full swayforge is installed, the installer stops: both write the same files, and the full version
already does everything lite does.

## Use

```
swayforge-lite                 settings app: Theme · Layout · Look · Wallpaper (Super+I)
swayforge-lite theme NAME      switch theme   (--next, --list)
swayforge-lite layout NAME     switch layout  (--next, --list)
swayforge-lite apply           write all theme files again
swayforge-lite update          newest version from GitHub
```

In the app, every change is applied right away. Moving through the theme list colours the app itself, so
you see a theme before you pick it (Enter).

| Key | |
|---|---|
| `Super+I` | swayforge lite |
| `Super+Shift+T` / `Super+Shift+B` | next theme / next layout |
| `Super+Return` · `Super+R` · `Super+Q` | terminal · launcher · close window |
| `Super+Escape` | power menu |
| `Super+Shift+X` | lock |
| `Print` / `Shift+Print` | screenshot of an area / of everything → clipboard |
| `Super+1…0`, `Super+Shift+1…0` | workspaces, move window there |

The rest of the shortcuts are the full version's defaults without the helpers lite doesn't have.

## Your own changes

Same as in the full version: your own lines go into files that are never overwritten –
`~/.config/sway/custom.conf`, `~/.config/waybar/style.css` and `config.jsonc`, `~/.config/kitty/kitty.conf`,
`~/.config/rofi/config.rasi`, `~/.zshrc`. Settings live in `~/.config/swayforge/settings.toml`.

## Full version, removing

- **To full swayforge:** remove lite (`lite/uninstall.sh`), then run the full installer (`./install.sh` in
  the repository). Your settings carry over.
- **Remove:** `lite/uninstall.sh` removes the app; the theme files and settings stay, so your desktop keeps
  its look.
