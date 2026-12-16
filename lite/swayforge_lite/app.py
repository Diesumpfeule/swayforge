"""swayforge lite – the settings app: theme, layout, look and wallpaper. Every change is applied
right away (a moment after the last key press), so you see it on your desktop as you go."""
from __future__ import annotations

from rich.markup import escape
from rich.text import Text
from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import (Footer, Header, Input, Label, ListItem, ListView, Select, Static, Switch,
                             TabbedContent, TabPane)

from swayforge import layouts, paths, render, settings, themes

SWATCH_KEYS = ("base", "surface", "accent", "accent2", "red", "green", "yellow", "blue", "magenta", "cyan")
ACCENTS = ("", "accent2", "red", "green", "yellow", "blue", "magenta", "cyan")


def swatch(t: themes.Theme) -> Text:
    txt = Text()
    for k in SWATCH_KEYS:
        txt.append("   ", style=f"on {t.colors[k]}")
    return txt


def nums(*values) -> list[tuple[str, object]]:
    return [(str(v), v) for v in values]


# (settings path, label, kind, choices) – kind: switch | select | text
FIELDS: list[tuple[str, str, list[tuple[str, str, str, list]]]] = [
    ("Windows", "", [
        ("look.gaps_inner", "Gaps between windows", "select", nums(0, 2, 4, 6, 8, 10, 12, 16, 20, 24)),
        ("look.gaps_outer", "Gaps at the screen edge", "select", nums(0, 2, 4, 6, 8, 12, 16)),
        ("look.border", "Border width", "select", nums(0, 1, 2, 3, 4, 6)),
        ("look.smart_gaps", "No gaps with a single window", "switch", []),
        ("look.title_bars", "Title bars", "switch", []),
        ("look.tiling_only", "Tiling only (dialogs tile too)", "switch", []),
    ]),
    ("Bar, launcher, notifications", "", [
        ("look.radius", "Corner radius", "select", nums(0, 2, 4, 6, 8, 10, 12, 16)),
        ("look.ui_opacity", "See-through", "select",
         [("Off – layout default", 1.0)] + [(f"{round((1 - v) * 100)} %", v) for v in (0.9, 0.8, 0.7, 0.6, 0.5, 0.4)]),
        ("bar.height", "Bar height", "select", nums(24, 26, 28, 30, 32, 34, 36, 40, 44, 48)),
        ("bar.window_title", "Window title", "switch", []),
        ("bar.cpu", "CPU", "switch", []),
        ("bar.memory", "Memory", "switch", []),
        ("bar.temperature", "Temperature", "switch", []),
        ("bar.network", "Network", "select", [("Name", "name"), ("IP address", "ip"), ("Icon", "icon"), ("Off", "off")]),
        ("bar.audio", "Volume", "switch", []),
        ("bar.mic", "Microphone", "switch", []),
        ("bar.bluetooth", "Bluetooth", "switch", []),
        ("bar.battery", "Battery (laptops)", "switch", []),
        ("bar.media", "Now playing", "switch", []),
        ("bar.tray", "Tray", "switch", []),
        ("bar.clock_format", "Clock (strftime)", "text", []),
        ("bar.date_format", "Date (strftime, empty = none)", "text", []),
    ]),
    ("Colours & fonts", "", [
        ("theme.accent", "Accent colour", "select", [("Theme default" if not a else a, a) for a in ACCENTS]),
        ("theme.font_size", "Font size", "select", nums(9, 10, 11, 12, 13, 14, 15, 16)),
        ("theme.font_everywhere", "Same font in every app", "switch", []),
    ]),
    ("Terminal", "", [
        ("general.terminal", "Terminal", "select", [("kitty", "kitty"), ("Alacritty", "alacritty")]),
        ("look.terminal_opacity", "Terminal see-through", "select",
         [("Off", 1.0)] + [(f"{round((1 - v) * 100)} %", v) for v in (0.95, 0.9, 0.85, 0.8, 0.7)]),
        ("shell.spaceship", "Spaceship prompt (zsh)", "switch", []),
        ("shell.fastfetch_on_start", "Theme art when a terminal opens", "switch", []),
    ]),
    ("Keyboard", "", [
        ("input.kb_layout", "Layout (e.g. us, de, ch)", "text", []),
        ("input.kb_variant", "Variant (e.g. nodeadkeys)", "text", []),
    ]),
]


def wid(path: str) -> str:
    return "f__" + path.replace(".", "__")


def path_of(widget_id: str) -> str:
    return widget_id[3:].replace("__", ".")


class ThemeItem(ListItem):
    def __init__(self, t: themes.Theme) -> None:
        super().__init__()
        self.t = t

    def compose(self) -> ComposeResult:
        yield Horizontal(Label(f"{self.t.label:<30}", classes="name"), Label(swatch(self.t)))


class LayoutItem(ListItem):
    def __init__(self, lay: dict) -> None:
        super().__init__()
        self.lay = lay

    def compose(self) -> ComposeResult:
        yield Label(f"[b]{escape(self.lay['label']):<20}[/b] [dim]{escape(self.lay['desc'])}[/]")


class WallItem(ListItem):
    def __init__(self, value: str, label: str) -> None:
        super().__init__()
        self.value = value
        self.text = label

    def compose(self) -> ComposeResult:
        yield Label(escape(self.text))


class LiteApp(App):
    ENABLE_COMMAND_PALETTE = False
    TITLE = "swayforge lite"
    SUB_TITLE = "themes & layouts"
    CSS = """
    TabPane { padding: 0 1; }
    ListView { height: 1fr; border: round $panel; }
    ListView > ListItem { padding: 0 1; }
    ThemeItem Horizontal { height: 1; }
    ThemeItem .name { width: 32; }
    #layout_preview { height: auto; min-height: 5; border: round $accent; padding: 0 1; margin-top: 1; }
    .hint { color: $text-muted; margin: 0 0 1 0; }
    .section { text-style: bold; background: $panel; padding: 0 1; margin-top: 1; }
    .frow { height: 1; padding: 0 1; }
    .frow:odd { background: $panel 40%; }
    .frow Label { width: 1fr; }
    .frow Select { width: 28; }
    .frow Select > SelectCurrent { border: none; height: 1; padding: 0 1; }
    .frow Input { width: 28; border: none; height: 1; padding: 0 1; background: $panel; }
    .frow Switch { width: 10; border: none; height: 1; padding: 0; margin-right: 18; }
    TabbedContent { height: 1fr; }
    #status { height: 1; color: $text-muted; padding: 0 1; }
    """
    BINDINGS = [
        Binding("a", "apply", "Apply again"),
        Binding("ctrl+t", "next_theme", "Next theme"),
        Binding("ctrl+l", "next_layout", "Next layout"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.s = settings.load()
        self.all_themes = themes.all_themes()
        self._timer = None
        self._loading = True

    # ── building ────────────────────────────────────────────────────────
    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent(initial="tab-theme"):
            with TabPane("Theme", id="tab-theme"):
                yield Static("Enter applies a theme · the app shows it as you move through the list", classes="hint")
                yield ListView(*[ThemeItem(t) for t in self.all_themes.values()], id="themes")
            with TabPane("Layout", id="tab-layout"):
                yield Static("How the bar, launcher and notifications look – with any theme. Enter applies.",
                             classes="hint")
                yield ListView(*[LayoutItem(l) for l in layouts.all_layouts()], id="layouts")
                yield Static("", id="layout_preview")
            with TabPane("Look", id="tab-look"):
                with VerticalScroll():
                    for title, _hint, rows in FIELDS:
                        yield Static(title, classes="section")
                        for path, label, kind, choices in rows:
                            yield self.field(path, label, kind, choices)
            with TabPane("Wallpaper", id="tab-wall"):
                yield Static(f"Your own pictures: put them into {paths.WALLPAPER_DIR}", classes="hint")
                yield ListView(*self.wall_items(), id="walls")
        yield Static("", id="status")
        yield Footer()

    def field(self, path: str, label: str, kind: str, choices: list) -> Horizontal:
        value = settings.get(self.s, path)
        if kind == "switch":
            w = Switch(value=bool(value), id=wid(path))
        elif kind == "select":
            opts = list(choices)
            if value not in [v for _l, v in opts]:          # a value set elsewhere (by hand, full version)
                opts.append((str(value), value))
            w = Select(opts, value=value, allow_blank=False, id=wid(path))
        else:
            w = Input(str(value), id=wid(path))
        return Horizontal(Label(label), w, classes="frow")

    def wall_items(self) -> list[WallItem]:
        items = [WallItem("theme", "◆ The theme's own wallpaper (made for every theme)"),
                 WallItem("solid", "■ Solid colour (the theme's background)")]
        folder = paths.WALLPAPER_DIR
        if folder.is_dir():
            pics = sorted(p for p in folder.iterdir()
                          if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
            items += [WallItem(str(p), p.name) for p in pics]
        return items

    def on_mount(self) -> None:
        self.preview_theme(self.s["theme"]["name"])
        ids = list(self.all_themes)
        cur = self.s["theme"]["name"]
        lv = self.query_one("#themes", ListView)
        lv.index = ids.index(cur) if cur in ids else 0
        lays = [l["id"] for l in layouts.all_layouts()]
        lay = self.s["bar"]["layout"]
        self.query_one("#layouts", ListView).index = lays.index(lay) if lay in lays else 0
        self.query_one("#layout_preview", Static).update(escape(layouts.get(lay).preview))
        walls = [w.value for w in self.query_one("#walls", ListView).children if isinstance(w, WallItem)]
        wp = self.s["theme"]["wallpaper"]
        self.query_one("#walls", ListView).index = walls.index(wp) if wp in walls else 0
        self.status(f"Theme: {self.theme_label()} · Layout: {layouts.get(lay).label}")
        lv.focus()
        self.call_after_refresh(self._loaded)

    def _loaded(self) -> None:
        self._loading = False

    # ── helpers ─────────────────────────────────────────────────────────
    def theme_label(self) -> str:
        t = self.all_themes.get(self.s["theme"]["name"])
        return t.label if t else self.s["theme"]["name"]

    def status(self, text: str) -> None:
        self.query_one("#status", Static).update(escape(text))

    def preview_theme(self, theme_id: str) -> None:
        """The app itself wears the theme you are looking at."""
        from textual.theme import Theme as TTheme
        t = themes.get(theme_id)
        c = t.with_accent(self.s["theme"].get("accent", "") if theme_id == self.s["theme"]["name"] else "")
        name = f"sfl-{t.id}"
        self.register_theme(TTheme(name=name, dark=t.dark, primary=c["accent"], secondary=c["accent2"],
                                   accent=c["accent"], background=c["base"], surface=c["mantle"], panel=c["surface"],
                                   foreground=c["text"], warning=c["yellow"], error=c["red"], success=c["green"]))
        self.theme = name

    def changed(self, now: bool = False) -> None:
        """Save, then apply a moment after the last change (typing a value doesn't apply every key)."""
        if self._loading:
            return
        settings.tidy(self.s)
        settings.save(self.s)
        if self._timer is not None:
            self._timer.stop()
        self._timer = self.set_timer(0.1 if now else 0.7, self.action_apply)

    def action_apply(self) -> None:
        self.status("Applying …")
        self.run_worker(self._apply, thread=True, exclusive=True, group="apply")

    def _apply(self) -> None:
        try:
            res = render.apply(self.s)
        except Exception as e:                       # noqa: BLE001 – show it, keep the app open
            self.call_from_thread(self.notify, f"{type(e).__name__}: {e}", severity="error", timeout=10)
            self.call_from_thread(self.status, "Not applied")
            return
        if res.errors:
            self.call_from_thread(self.notify, "\n".join(res.errors)[:600], severity="error", timeout=12)
            self.call_from_thread(self.status, "Not applied – see the message")
            return
        for n in res.notes:
            if not n.startswith("reloaded"):
                self.call_from_thread(self.notify, n, timeout=6)
        self.call_from_thread(self.status, f"Applied · Theme: {self.theme_label()} · "
                                           f"Layout: {layouts.get(self.s['bar']['layout']).label}")

    # ── theme, layout, wallpaper lists ──────────────────────────────────
    @on(ListView.Highlighted, "#themes")
    def theme_highlighted(self, ev: ListView.Highlighted) -> None:
        if isinstance(ev.item, ThemeItem):
            self.preview_theme(ev.item.t.id)

    @on(ListView.Selected, "#themes")
    def theme_selected(self, ev: ListView.Selected) -> None:
        if isinstance(ev.item, ThemeItem):
            self.select_theme(ev.item.t)

    def select_theme(self, t: themes.Theme) -> None:
        changed = themes.apply_style(self.s, t, self.all_themes.get(self.s["theme"]["name"]))
        self.s["theme"]["name"] = t.id
        self.refresh_fields()
        self.preview_theme(t.id)
        if changed:
            self.notify(f"{t.label} brings its own style: {', '.join(changed)}", timeout=5)
        self.changed(now=True)

    @on(ListView.Highlighted, "#layouts")
    def layout_highlighted(self, ev: ListView.Highlighted) -> None:
        if isinstance(ev.item, LayoutItem):
            self.query_one("#layout_preview", Static).update(escape(layouts.get(ev.item.lay["id"]).preview))

    @on(ListView.Selected, "#layouts")
    def layout_selected(self, ev: ListView.Selected) -> None:
        if isinstance(ev.item, LayoutItem):
            self.select_layout(ev.item.lay["id"])

    def select_layout(self, layout_id: str) -> None:
        self.s["bar"]["layout"] = layout_id
        self.changed(now=True)

    @on(ListView.Selected, "#walls")
    def wall_selected(self, ev: ListView.Selected) -> None:
        if isinstance(ev.item, WallItem):
            self.s["theme"]["wallpaper"] = ev.item.value
            self.changed(now=True)

    def action_next_theme(self) -> None:
        lv = self.query_one("#themes", ListView)
        lv.index = ((lv.index or 0) + 1) % len(self.all_themes)
        item = lv.highlighted_child
        if isinstance(item, ThemeItem):
            self.select_theme(item.t)

    def action_next_layout(self) -> None:
        lv = self.query_one("#layouts", ListView)
        lv.index = ((lv.index or 0) + 1) % len(lv.children)
        item = lv.highlighted_child
        if isinstance(item, LayoutItem):
            self.query_one("#layout_preview", Static).update(escape(layouts.get(item.lay["id"]).preview))
            self.select_layout(item.lay["id"])

    # ── look fields ─────────────────────────────────────────────────────
    def refresh_fields(self) -> None:
        """A theme's style can change radius and font size – show the new values."""
        with self.prevent(Switch.Changed, Select.Changed, Input.Changed):
            for _t, _h, rows in FIELDS:
                for path, _label, kind, _c in rows:
                    value = settings.get(self.s, path)
                    w = self.query_one(f"#{wid(path)}")
                    if kind == "switch":
                        w.value = bool(value)
                    elif kind == "select":
                        try:
                            w.value = value
                        except Exception:            # noqa: BLE001 – a value that isn't in the list
                            pass
                    else:
                        w.value = str(value)

    @on(Switch.Changed)
    def switch_changed(self, ev: Switch.Changed) -> None:
        if ev.switch.id and ev.switch.id.startswith("f__"):
            path = path_of(ev.switch.id)
            if settings.get(self.s, path) != bool(ev.value):
                settings.set_(self.s, path, bool(ev.value))
                self.changed()

    @on(Select.Changed)
    def select_changed(self, ev: Select.Changed) -> None:
        if ev.select.id and ev.select.id.startswith("f__") and ev.value is not Select.BLANK:
            path = path_of(ev.select.id)
            if settings.get(self.s, path) != ev.value:
                settings.set_(self.s, path, ev.value)
                self.changed()

    @on(Input.Changed)
    def input_changed(self, ev: Input.Changed) -> None:
        inp = ev.input
        if not (inp.id and inp.id.startswith("f__")):
            return
        path, new = path_of(inp.id), inp.value.strip()
        old = settings.get(self.s, path)
        if old == new:
            return
        settings.set_(self.s, path, new)
        settings.tidy(self.s)
        if settings.get(self.s, path) != new:           # doesn't fit (e.g. a space in a layout name)
            settings.set_(self.s, path, old)
            self.status(f"“{new}” doesn't fit here – keeping “{old}”")
            return
        self.changed()


def main() -> None:
    LiteApp().run()


if __name__ == "__main__":
    main()
