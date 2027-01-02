# -*- coding: utf-8 -*-
"""The colours of every SkillFishOS window, taken from the desktop theme in use.

Three cases:
  - our brass theme (SkillFish Steampunk): the palette our windows always had;
  - our other themes: Abyss (graphite and teal), Coral (carbon and red), Medusa
    (indigo and violet), Pearl (light). theme/make-theme.py makes their colour
    schemes out of these same palettes;
  - any other KDE colour scheme, dark or light: the palette is worked out from
    that scheme, and every text is checked for contrast against its background.

No Qt in here: the palette is needed before a QApplication exists, and the tests
run without a display. An application must survive without this module, because
the two are in different packages:

    try:
        from palette import PALETTE, restyle
    except Exception:
        ...

A window reads the theme when it opens. watch() tells it when the desktop takes
another one, and what to do then is its choice: the Hub repaints itself, the
Control Center offers to open again.
"""
import configparser
import os
import re

BRASS = {
    "name": "steampunk", "dark": True,
    "bg": "#15110d", "side": "#110d09", "inset": "#120e0a",
    "card": "#1f1913", "card_hi": "#261f18",
    "border": "#33291f", "border_hi": "#4a3d2e", "field_border": "#3f3327",
    "text": "#ece0c8", "text2": "#b9a27a", "text3": "#8a7a5e",
    "accent": "#d8a849", "accent_dim": "#8a6a2a", "accent_hi": "#e8c878", "on_accent": "#1a130a",
    "button": "#2a2119", "button_hi": "#352a1f", "button_lo": "#201912",
    "primary": "#3d2f1c", "primary_hi": "#4d3b22", "primary_text": "#f4e2b8",
    "selected": "#2c2318", "rec": "#a8321f",
    "good": "#8fbf6a", "warn": "#e8703a", "bad": "#d85a5a", "info": "#7fd4ff", "violet": "#b98cff",
    "teal": "#5ad0c0", "blue": "#6a9fd8", "yellow": "#e0d05a", "copper": "#b06a3a", "pink": "#c78be0",
    "lime": "#9bd24f", "sand": "#e8c878",
    "grid": "#3a322a", "grid_hi": "#4a4036",
}

ABYSS = {
    "name": "abyss", "dark": True,
    "bg": "#14171c", "side": "#0f1216", "inset": "#0e1115",
    "card": "#1b2027", "card_hi": "#222832",
    "border": "#2a313b", "border_hi": "#3b4654", "field_border": "#343d49",
    "text": "#e6eaf0", "text2": "#98a3b2", "text3": "#76818f",
    "accent": "#2fb8a6", "accent_dim": "#1e7a70", "accent_hi": "#5fd6c6", "on_accent": "#06201c",
    "button": "#262d37", "button_hi": "#303946", "button_lo": "#1c222a",
    "primary": "#17423e", "primary_hi": "#1c544e", "primary_text": "#c9f5ee",
    "selected": "#1a2c30", "rec": "#b3303a",
    "good": "#6cc98a", "warn": "#f0925a", "bad": "#ec6a72", "info": "#6cbcf5", "violet": "#a995f5",
    "teal": "#4fd1c0", "blue": "#6d9eeb", "yellow": "#e3c85c", "copper": "#c98a63", "pink": "#d78bd0",
    "lime": "#a5d765", "sand": "#d9cfa8",
    "grid": "#2b323c", "grid_hi": "#3a4350",
}

CORAL = {
    "name": "coral", "dark": True,
    "bg": "#151315", "side": "#100e10", "inset": "#0e0c0e",
    "card": "#1e1a1d", "card_hi": "#262125",
    "border": "#352d32", "border_hi": "#4d4248", "field_border": "#42383e",
    "text": "#f2ebeb", "text2": "#b3a5a8", "text3": "#8d7f83",
    "accent": "#ff6b5c", "accent_dim": "#a8402f", "accent_hi": "#ff9d8f", "on_accent": "#2a0805",
    "button": "#2b2529", "button_hi": "#373035", "button_lo": "#201b1e",
    "primary": "#50231d", "primary_hi": "#652d25", "primary_text": "#ffded8",
    "selected": "#33201f", "rec": "#b3303a",
    "good": "#74c98a", "warn": "#f2ab5a", "bad": "#f0577e", "info": "#74bdf0", "violet": "#b79af0",
    "teal": "#58cdbf", "blue": "#7aa5ec", "yellow": "#e6cc62", "copper": "#d09472", "pink": "#e08fc8",
    "lime": "#aad66c", "sand": "#e3cdb4",
    "grid": "#352d32", "grid_hi": "#483d43",
}

MEDUSA = {
    "name": "medusa", "dark": True,
    "bg": "#13111f", "side": "#0e0c18", "inset": "#0d0b16",
    "card": "#1b182b", "card_hi": "#241f39",
    "border": "#302b4a", "border_hi": "#473f6c", "field_border": "#3c355a",
    "text": "#ece9f8", "text2": "#a8a2c4", "text3": "#837da2",
    "accent": "#a07bff", "accent_dim": "#6044ad", "accent_hi": "#c5abff", "on_accent": "#140a2e",
    "button": "#272142", "button_hi": "#322b53", "button_lo": "#1e1930",
    "primary": "#36266d", "primary_hi": "#443087", "primary_text": "#e8dfff",
    "selected": "#261e46", "rec": "#b3303a",
    "good": "#66d0a0", "warn": "#f2a266", "bad": "#f26a86", "info": "#5fcdf5", "violet": "#c48df2",
    "teal": "#52d6d0", "blue": "#7c9ff5", "yellow": "#e4ce6a", "copper": "#cf957c", "pink": "#ea8fd6",
    "lime": "#a9dc7a", "sand": "#d8cdb8",
    "grid": "#2d2845", "grid_hi": "#3e375d",
}

PEARL = {
    "name": "pearl", "dark": False,
    "bg": "#eef3f7", "side": "#e1e9f0", "inset": "#e7eef4",
    "card": "#ffffff", "card_hi": "#f3f7fa",
    "border": "#d2dde7", "border_hi": "#a9bbca", "field_border": "#b8c8d5",
    "text": "#16222e", "text2": "#46586a", "text3": "#637587",
    "accent": "#0f74b5", "accent_dim": "#8fbfe0", "accent_hi": "#0b5c92", "on_accent": "#ffffff",
    "button": "#e4ecf3", "button_hi": "#d6e2eb", "button_lo": "#eff4f8",
    "primary": "#cfe4f3", "primary_hi": "#b8d7ee", "primary_text": "#0a3a5c",
    "selected": "#d7e8f5", "rec": "#c0303a",
    "good": "#2c8040", "warn": "#b0570f", "bad": "#c13540", "info": "#1b6fc0", "violet": "#6a4fc4",
    "teal": "#0d7d72", "blue": "#2f63b8", "yellow": "#866a00", "copper": "#9a5a34", "pink": "#a6459d",
    "lime": "#4c7a11", "sand": "#7a6a32",
    "grid": "#d9e2ea", "grid_hi": "#bccad6",
}

OWN = {p["name"]: p for p in (BRASS, ABYSS, CORAL, MEDUSA, PEARL)}
OURS = {"SkillFish" + n.capitalize(): p for n, p in OWN.items()}        # by colour scheme
LOOKS = {"org.skillfish." + n: p for n, p in OWN.items()}               # by global theme
SCHEMES = ("/usr/share/color-schemes",)

# The colours of the lines in a chart and of the good/bad words. In a scheme of
# somebody else they keep their hue and are moved until they can be read.
HUES = ("good", "warn", "bad", "info", "violet", "teal", "blue", "yellow", "copper", "pink", "lime", "sand")


# ----------------------------------------------------------------- colours --
def rgb(colour):
    c = colour.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def hexa(values):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in values)


def mix(a, b, t):
    """Colour a moved towards b by t (0..1)."""
    return hexa(x + (y - x) * t for x, y in zip(rgb(a), rgb(b)))


def alpha(colour, a):
    return "rgba(%d,%d,%d,%s)" % (rgb(colour) + (("%.3f" % a).rstrip("0").rstrip("."),))


def luminance(colour):
    def lin(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in rgb(colour))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def readable(colour, background, least, also=None):
    """The colour itself, or the nearest one that reads on that background (on
    both, when a second one is given)."""
    end = "#ffffff" if luminance(background) < 0.18 else "#000000"
    for step in range(21):
        c = mix(colour, end, step / 20.0)
        if min(contrast(c, b) for b in (background, also or background)) >= least:
            return c
    return end


# ------------------------------------------------- the theme of the desktop --
def _config_home(home=None):
    if home:
        return os.path.join(home, ".config")
    return os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")


def _read(path):
    # KDE writes nested groups ([Colors:Header][Inactive]) and keys without a
    # value: a strict parser would refuse the file.
    ini = configparser.RawConfigParser(strict=False, allow_no_value=True, delimiters=("=",))
    ini.optionxform = str
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            ini.read_string(f.read())
    except (OSError, configparser.Error):
        return None
    return ini


def _cascade(home=None):
    home = _config_home(home)
    files = [os.path.join(home, "kdeglobals"), os.path.join(home, "kdedefaults", "kdeglobals"),
             "/etc/xdg/kdeglobals"]
    return [ini for ini in map(_read, files) if ini is not None]


def _scheme_file(name, home=None):
    data = os.path.join(home, ".local", "share") if home else os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    for folder in (os.path.join(data, "color-schemes"),) + SCHEMES:
        ini = _read(os.path.join(folder, name + ".colors"))
        if ini is not None:
            return ini
    return None


def _colour(ini, group, key):
    try:
        parts = ini.get("Colors:" + group, key).split(",")[:3]
        return hexa(int(p) for p in parts) if len(parts) == 3 else None
    except (configparser.Error, ValueError, AttributeError):
        return None


def from_scheme(ini, accent=None):
    """A whole palette worked out from a KDE colour scheme, or None."""
    bg = _colour(ini, "Window", "BackgroundNormal")
    text = _colour(ini, "Window", "ForegroundNormal")
    view = _colour(ini, "View", "BackgroundNormal")
    if not (bg and text and view):
        return None
    accent = (accent or _colour(ini, "Selection", "BackgroundNormal")
              or _colour(ini, "View", "DecorationFocus") or "#3daee9")
    button = _colour(ini, "Button", "BackgroundNormal") or bg
    dark = luminance(bg) < 0.18
    # The card must stand out from the window. On a light scheme it is the
    # lighter of the two (the paper); on a dark one, a step above the window.
    card = mix(bg, "#ffffff", 0.05) if dark else (view if luminance(view) >= luminance(bg)
                                                  else mix(bg, "#ffffff", 0.6))
    text = readable(text, card, 7.0, bg)
    p = {
        "name": "system", "dark": dark,
        "bg": bg, "side": mix(bg, "#000000", 0.18 if dark else 0.04),
        "inset": mix(bg, "#000000", 0.25) if dark else mix(card, bg, 0.35),
        "card": card, "card_hi": mix(card, text, 0.05),
        "border": mix(card, text, 0.14), "border_hi": mix(card, text, 0.28),
        "field_border": mix(card, text, 0.24),
        "text": text, "text2": readable(mix(text, card, 0.28), card, 4.6, bg),
        "text3": readable(mix(text, card, 0.45), card, 3.2, bg),
        "accent": readable(accent, card, 3.6, bg), "accent_dim": mix(accent, card, 0.35),
        "accent_hi": readable(mix(accent, text, 0.25), card, 4.6, bg),
        "button": button if contrast(button, card) > 1.05 else mix(card, text, 0.07),
        "primary": mix(card, accent, 0.28), "primary_hi": mix(card, accent, 0.42),
        "selected": mix(bg, accent, 0.20), "rec": "#b3303a",
        "grid": mix(card, text, 0.13), "grid_hi": mix(card, text, 0.24),
    }
    p["on_accent"] = "#ffffff" if contrast("#ffffff", p["accent"]) >= 3.2 else "#101010"
    p["button_hi"] = mix(p["button"], text, 0.09)
    p["button_lo"] = mix(p["button"], bg, 0.45)
    p["primary_text"] = readable(text, p["primary_hi"], 5.0)
    for h in HUES:
        p[h] = readable((ABYSS if dark else PEARL)[h], card, 3.4, bg)
    return p


def detect(home=None):
    """The palette for the desktop theme in use, of this user or of the one whose
    home is given (the web panel runs as root and asks for the desktop user).

    The colour scheme decides, not the global theme: somebody can keep our theme
    and choose other colours. Without any of the two it is not a Plasma desktop,
    or a home that never chose: brass, as always.
    """
    layers = _cascade(home)

    def first(group, key):
        for ini in layers:
            v = ini.get(group, key, fallback=None)
            if v:
                return v
        return None

    name = first("General", "ColorScheme")
    look = first("KDE", "LookAndFeelPackage")
    if name in OURS:
        return dict(OURS[name])
    if not name and (look in LOOKS or not look):
        return dict(LOOKS.get(look, BRASS))
    accent = None
    raw = first("General", "AccentColor")
    # Our accent, left behind by our theme, says nothing about this scheme.
    if raw and re.match(r"^\d+,\d+,\d+", raw):
        c = hexa(int(v) for v in raw.split(",")[:3])
        accent = None if c in {p["accent"] for p in OWN.values()} else c
    for ini in ([_scheme_file(name, home)] if name else []) + layers:
        found = from_scheme(ini, accent) if ini is not None else None
        if found:
            return found
    return dict(BRASS)



# A light theme for the web panel, where there may be no KDE scheme to read.
LIGHT = """[Colors:Window]
BackgroundNormal=243,245,248
ForegroundNormal=28,34,42
[Colors:View]
BackgroundNormal=255,255,255
ForegroundNormal=28,34,42
[Colors:Button]
BackgroundNormal=236,240,244
[Colors:Selection]
BackgroundNormal=20,136,122
"""


def web_themes(home=None):
    """The themes offered by the web panel, by name."""
    ini = configparser.RawConfigParser()
    ini.optionxform = str
    ini.read_string(LIGHT)
    return {"desktop": detect(home), **{n: dict(p) for n, p in OWN.items()},
            "light": dict(from_scheme(ini), name="light")}

# ------------------------------------- the style sheets written in brass --
# The Hub, the first-run window and the small tools have their colours written in
# the style sheet of each widget. Each of those brass tones has one meaning; this
# table says which, so the same sheet works in every theme.
ROLES = {
    "#f1e3c6": "text", "#ece0c8": "text", "#fff3d6": "text", "#d9c8a8": "text", "#efe6d3": "text",
    "#cdbb95": "text", "#cbb98f": "text",
    "#b9a07a": "text2", "#b9a27a": "text2", "#a8966f": "text2", "#a9967a": "text2", "#c9b8a8": "text2",
    "#b6a378": "text2", "#9b8a63": "text2",
    "#8a7a55": "text3", "#7f6f55": "text3", "#8a6a2a": "text3",
    "#4a4036": "grid_hi", "#3a322a": "grid",
    "#d8a849": "accent", "#e8c878": "accent_hi", "#c8a45c": "accent", "#e8bb63": "accent_hi",
    "#7a6034": "accent_dim", "#1a130a": "on_accent",
    "#171206": "card", "#1a140b": "card", "#1f1913": "card", "#15110a": "card", "#1c150c": "card",
    "#1d1609": "card_hi", "#1d1608": "card_hi", "#261f18": "card_hi",
    "#0b0905": "bg", "#0d0b06": "bg", "#15110d": "bg", "#0f0c07": "side",
    "#120f0a": "inset", "#100c06": "inset", "#0e0b08": "inset",
    "#33291f": "border", "#241b10": "button", "#241b0f": "bg", "#c9b89a": "text2",
    "#9ccf6a": "good", "#5fd24f": "good", "#aee07c": "good",
    "#e0b0a0": "bad", "#cf8a6a": "bad", "#cf6a4a": "bad", "#ff9a7a": "bad", "#e0553c": "bad",
}
# The same, for the tones written as "216,168,73" inside rgba().
TRIPLES = {"216,168,73": "accent", "156,207,106": "good", "207,138,106": "bad"}
_TICK = re.compile(r"/usr/share/(?:skillfish/ui/check-\w+|icons/SkillFishSteampunk/[\w/-]+/dialog-ok)\.svg")
_HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
_RGBA = re.compile(r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,")


def restyle(sheet, palette=None):
    """A style sheet written in brass, in the colours of the theme in use.

    In the brass theme the text comes back exactly as it was."""
    p = palette or PALETTE
    if p["name"] == "steampunk":
        return sheet

    def one(m):
        c = m.group().lower()
        if c == "#10240a":                      # the text on a green button
            return "#ffffff" if contrast("#ffffff", p["good"]) >= contrast("#101010", p["good"]) else "#101010"
        return p[ROLES[c]] if c in ROLES else m.group()

    def triple(m):
        role = TRIPLES.get(",".join(m.groups()))
        return "rgba(%d,%d,%d," % rgb(p[role]) if role else m.group()

    # The tick has to show on the accent, and the brass one is a gear eye.
    tick = "check-dark" if luminance(p["on_accent"]) < 0.4 else "check-light"
    sheet = _TICK.sub("/usr/share/skillfish/ui/%s.svg" % tick, sheet)
    return _RGBA.sub(triple, _HEX.sub(one, sheet))


def qt_palette(palette=None):
    """The same colours as a QPalette, for whatever a style sheet does not name:
    the inside of a scroll area, a message box, a file dialog. Left alone those
    take the desktop colours, and with a light theme they were white patches in
    a dark window."""
    from PyQt6.QtGui import QColor, QPalette
    p = palette or PALETTE
    q = QPalette()
    R, G = QPalette.ColorRole, QPalette.ColorGroup
    for role, name in ((R.Window, "bg"), (R.WindowText, "text"), (R.Base, "inset"),
                       (R.AlternateBase, "card"), (R.Text, "text"), (R.Button, "button"),
                       (R.ButtonText, "text"), (R.BrightText, "accent_hi"), (R.Highlight, "accent_dim"),
                       (R.HighlightedText, "primary_text"), (R.ToolTipBase, "card_hi"),
                       (R.ToolTipText, "text"), (R.PlaceholderText, "text3"), (R.Link, "accent_hi"),
                       (R.Light, "border_hi"), (R.Midlight, "border"), (R.Mid, "border"),
                       (R.Dark, "inset"), (R.Shadow, "side")):
        q.setColor(role, QColor(p[name]))
    for role in (R.WindowText, R.Text, R.ButtonText):
        q.setColor(G.Disabled, role, QColor(p["text3"]))
    return q


def adopt(new):
    """Make these the colours in use, for everybody who already holds PALETTE."""
    PALETTE.clear()
    PALETTE.update(new)


def watch(parent, callback, wait_ms=800):
    """Call callback(palette) when the theme of the desktop changes.

    KDE writes a theme in several steps, each time replacing the file: so the
    folder is watched as well as the file, and nothing is read until it has been
    quiet for a moment. The return value is the watcher; it lives with parent.
    """
    from PyQt6.QtCore import QFileSystemWatcher, QTimer
    home = _config_home()
    files = [os.path.join(home, "kdeglobals"), os.path.join(home, "kdedefaults", "kdeglobals")]
    watcher, timer = QFileSystemWatcher(parent), QTimer(parent)
    timer.setSingleShot(True)
    timer.setInterval(wait_ms)

    def stamp():
        out = []
        for f in files:
            try:
                st = os.stat(f)
                out.append((st.st_mtime_ns, st.st_size, st.st_ino))
            except OSError:
                out.append(None)
        return out

    def arm():
        wanted = [p for p in [os.path.dirname(f) for f in files] + files if os.path.exists(p)]
        missing = set(wanted) - set(watcher.files()) - set(watcher.directories())
        if missing:
            watcher.addPaths(sorted(missing))

    seen = {"stamp": stamp(), "palette": dict(PALETTE)}

    def look():
        arm()
        now = stamp()
        if now == seen["stamp"]:
            return
        seen["stamp"] = now
        new = detect()
        if new != seen["palette"]:
            seen["palette"] = new
            callback(new)

    timer.timeout.connect(look)
    watcher.directoryChanged.connect(lambda _p: timer.start())
    watcher.fileChanged.connect(lambda _p: timer.start())
    arm()
    return watcher


PALETTE = detect()
