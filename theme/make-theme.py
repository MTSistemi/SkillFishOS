#!/usr/bin/env python3
"""Make the themes Coral, Medusa and Pearl out of their palettes.

usage: make-theme.py [--pictures FOLDER] [name ...]

The colours are those of system/usr/share/skillfish/palette.py: the desktop and our own
windows cannot drift apart. From there come the colour scheme, the global theme and the
icons, and the colours of the terminal (those of Abyss too, which has nothing else from
here). What is made is kept in the repository, so that building a package needs nothing.

Icons: the folders and the small system icons are the drawings of Abyss in the colours of
the theme. The applications have pictures (theme/looks/<name>/<subject>.webp), made with
Z-Image Turbo, cut out here with the outline every icon has. Small ones, and any that is
missing, are drawn like those of Abyss: a picture of 22 pixels is a dark spot. --pictures
takes new ones from the 1024x1024 originals in FOLDER/<name>/<subject>.png, and the
wallpaper from FOLDER/<name>/wallpaper.png. The fish is ours and is never redrawn.
"""
import argparse
import importlib.util
import io
import json
import pathlib
import re
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "system" / "usr" / "share" / "skillfish"))
import palette as pal  # noqa: E402

spec = importlib.util.spec_from_file_location("abyss_icons", HERE / "abyss" / "make-icons.py")
draw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(draw)

THEMES = {
    "coral": ("Carbon and red, with the light of embers", "Carbonio e rosso, con la luce della brace"),
    "medusa": ("Indigo and violet, like a jellyfish at night", "Indaco e viola, come una medusa di notte"),
    "pearl": ("Light: white and ocean blue", "Chiaro: bianco e blu oceano"),
}
# the picture -> the icons that wear it
SUBJECTS = {
    "ai": ["skillfish-ai"], "console": ["skillfish-console"], "control-center": ["skillfish-control-center"],
    "emulators": ["skillfish-emulators", "skillfish-emudeck"], "fan": ["skillfish-fan"], "games": ["skillfish-giochi"],
    "hub": ["skillfish-hub"], "hud": ["skillfish-hud"], "info": ["skillfish-info"], "installer": ["skillfish-installer"],
    "iso-mount": ["skillfish-iso-mount"], "kernel": ["skillfish-kernel", "skillfishos-kernel"],
    "monitor": ["skillfish-monitor"], "profiles": ["skillfish-profili"], "remote": ["skillfish-remote"],
    "snapshots": ["skillfish-snapshots"], "theme": ["skillfish-theme"], "tuner": ["skillfish-tuner"],
    "encoder": ["skillfish-vaapi-encoder"], "archive-keyring": ["skillfishos-archive-keyring"],
}
SIZES = (22, 32, 48, 64, 128, 256)
DRAWN = (22, 32)                         # the sizes at which an app wears the drawing


def triple(colour):
    return ",".join(str(v) for v in pal.rgb(colour))


def scheme(name, p):
    """The colour scheme of Plasma."""
    dark = p["dark"]
    deep = "#000000" if dark else p["text"]
    view, window = (pal.mix(p["bg"], deep, 0.14), p["card"]) if dark else ("#ffffff", p["bg"])
    selection = p["accent_dim"] if dark else p["accent"]
    hover = pal.mix(p["accent"], "#ffffff", 0.18)

    def group(title, normal, alternate, text=p["text"], weak=p["text2"], active=p["accent_hi"]):
        def seen(role):                  # a link has to be read on the selection too
            return pal.readable(p[role], normal, 3.2)
        row = [("BackgroundNormal", normal), ("BackgroundAlternate", alternate), ("ForegroundNormal", text),
               ("ForegroundInactive", weak), ("ForegroundActive", active), ("ForegroundLink", seen("info")),
               ("ForegroundVisited", seen("violet")), ("ForegroundNegative", seen("bad")), ("ForegroundNeutral", seen("warn")),
               ("ForegroundPositive", seen("good")), ("DecorationFocus", p["accent"]), ("DecorationHover", hover)]
        return f"[{title}]\n" + "".join(f"{k}={triple(v)}\n" for k, v in row)

    title = "SkillFish" + name.capitalize()
    bar = pal.mix(window, p["text"], 0.03)
    groups = [
        group("Colors:Button", p["button"], p["button_lo"]),
        group("Colors:Selection", selection, pal.mix(selection, deep, 0.18), "#ffffff", pal.mix("#ffffff", selection, 0.25), "#ffffff"),
        group("Colors:Tooltip", p["card_hi"], p["card"]),
        group("Colors:View", view, pal.mix(view, p["text"], 0.03)),
        group("Colors:Window", window, pal.mix(window, p["text"], 0.03)),
        group("Colors:Complementary", p["inset"] if dark else p["side"], p["card"]),
        group("Colors:Header", bar, window),
        group("Colors:Header][Inactive", window, bar),
    ]
    return f"""[General]
Name=SkillFish {name.capitalize()}
ColorScheme={title}
shadeSortColumn=true
AccentColor={triple(p['accent'])}

[ColorEffects:Disabled]
Color=56,62,72
ColorAmount=0
ColorEffect=0
ContrastAmount=0.65
ContrastEffect=1
IntensityAmount=0.1
IntensityEffect=2

[ColorEffects:Inactive]
ChangeSelectionColor=true
Color=112,111,110
ColorAmount=0.025
ColorEffect=2
ContrastAmount=0.1
ContrastEffect=2
Enable=false
IntensityAmount=0
IntensityEffect=0

""" + "\n".join(groups) + f"""
[KDE]
contrast=4

[WM]
activeBackground={triple(window)}
activeBlend={triple(p['text'])}
activeForeground={triple(p['text'])}
inactiveBackground={triple(pal.mix(window, deep, 0.12 if dark else 0.03))}
inactiveBlend={triple(p['text2'])}
inactiveForeground={triple(p['text2'])}
"""


def terminal(name, p):
    """The colours of Konsole. Each can be read on the background, yellow on white included;
    on white "white" is a grey, or what a program writes in it would be gone."""
    dark = p["dark"]
    ground = pal.mix(p["bg"], "#000000", 0.14) if dark else "#ffffff"
    end, less = ("#ffffff", 0.24) if dark else ("#000000", 0.18)
    hues = [pal.readable(p[r], ground, 4.5) for r in ("bad", "good", "yellow", "blue", "violet", "teal")]
    black = (pal.mix(ground, p["text"], 0.16), p["text3"]) if dark else (p["text"], p["text2"])
    white = (pal.mix(p["text"], ground, 0.16), pal.mix(p["text"], end, 0.6)) if dark else (p["text3"], p["text2"])
    rows = [("Background", ground, p["card"] if dark else p["card_hi"]), ("Foreground", p["text"], pal.mix(p["text"], end, 0.5)),
            ("Color0", *black), *((f"Color{n}", c, pal.mix(c, end, less)) for n, c in enumerate(hues, 1)), ("Color7", *white)]
    text = "".join(f"[{key}]\nColor={triple(a)}\n\n[{key}Faint]\nColor={triple(a if key == 'Background' else pal.mix(a, ground, 0.24))}\n\n"
                   f"[{key}Intense]\nColor={triple(b)}\n\n" for key, a, b in rows)
    return text + f"[General]\nDescription=SkillFish {name.capitalize()}\nOpacity=1\nWallpaper=\n"


def profile(name):
    """What Konsole opens with this theme."""
    title = name.capitalize()
    return f"[Appearance]\nColorScheme=SkillFish{title}\n\n[General]\nName=SkillFish {title}\nParent=FALLBACK/\n"


def look(name):
    """The global theme: {file: text}"""
    title = "SkillFish" + name.capitalize()
    defaults = (HERE / "look-and-feel/org.skillfish.abyss/contents/defaults").read_text(encoding="utf-8")
    meta = json.loads((HERE / "look-and-feel/org.skillfish.abyss/metadata.json").read_text(encoding="utf-8"))
    meta["KPlugin"].update({"Id": "org.skillfish." + name, "Name": "SkillFish " + name.capitalize(),
                            "Description": THEMES[name][0], "Description[it]": THEMES[name][1]})
    return {"contents/defaults": defaults.replace("SkillFishAbyss", title),
            "metadata.json": json.dumps(meta, indent=4, ensure_ascii=False) + "\n"}


def colours_of(name, p):
    """What the drawings of Abyss are coloured with -> the same thing here."""
    dark = p["dark"]
    light = pal.mix(p["accent"], "#ffffff", 0.45) if dark else p["accent"]
    tile = (pal.mix(p["card_hi"], "#ffffff", 0.05), pal.mix(p["bg"], "#000000", 0.15)) if dark else ("#ffffff", "#dfe8f0")
    table = {"#2a303b": tile[0], "#11141a": tile[1],
             "#3a424f": pal.mix(p["card_hi"], "#ffffff", 0.10) if dark else "#ffffff",
             "#1c212a": p["card"] if dark else "#e3ebf2",
             "#2fb8a6": p["accent"], "#1b6f69": p["accent_dim"] if dark else p["accent_hi"], "#8ff0df": light}
    hues = {"sea": (light, p["accent"])}
    for hue, role in (("sky", "blue"), ("violet", "violet"), ("amber", "yellow"), ("coral", "copper"), ("lime", "good")):
        hues[hue] = (pal.mix(p[role], "#ffffff", 0.35) if dark else p[role], p[role])
    hues["ice"] = ("#f4f7fb", p["text2"]) if dark else (p["text2"], p["text"])
    return table, hues


def drawn(name, p):
    """The vector icons: {path: text}"""
    table, hues = colours_of(name, p)

    def paint(text):
        text = re.sub("|".join(table), lambda m: table[m.group()], text)
        if not p["dark"]:                # the rim of light on the edge, on white, is a shade
            text = re.sub(r'(id="e".*?)</linearGradient>', lambda m: m.group().replace("#ffffff", p["border_hi"])
                          .replace('0.340', '0.9').replace('0.300', '0.9').replace('0.060', '0.7').replace('0.030', '0.9'), text, flags=re.S)
        return text

    out, before = {}, draw.HUES
    draw.HUES = {**before, **hues}
    try:
        for icon, (hue, glyph) in draw.GLYPHS.items():
            out[f"scalable/apps/{icon}.svg"] = paint(draw.icon(hue, glyph))
        for icon, (hue, glyph) in draw.SYSTEM.items():
            out[f"scalable/places/{icon}.svg"] = paint(draw.icon(hue, glyph))
        for icon, glyph in draw.PLACES.items():
            out[f"scalable/places/{icon}.svg"] = paint(draw.folder(glyph))
        for icon, path in draw.SMALL.items():
            out[f"22x22/places/{icon}.svg"] = draw.small(path, p["accent"])
        for icon, same in draw.ALIASES.items():
            for where in ("scalable", "22x22"):
                out[f"{where}/places/{icon}.svg"] = out[f"{where}/places/{same}.svg"]
    finally:
        draw.HUES = before
    return out


def index(name, p, folders):
    text = (HERE / "icons/SkillFishAbyss/index.theme").read_text(encoding="utf-8")
    text = text.replace("Name=SkillFish Abyss", "Name=SkillFish " + name.capitalize())
    text = text.replace("Comment=Dark icons", "Comment=Icons")
    if not p["dark"]:
        text = text.replace("Inherits=breeze-dark,hicolor", "Inherits=breeze,hicolor")
    head, *blocks = text.split("\n\n")
    head = re.sub(r"^Directories=.*$", "Directories=" + ",".join(folders), head, flags=re.M)
    return "\n\n".join([head, *(b.rstrip("\n") for b in blocks if b.split("]")[0].lstrip("[") in folders)]) + "\n"


# --------------------------------------------------------------------------- pictures --
def outline(size):
    """The squircle every icon has, as a mask."""
    from PIL import Image, ImageDraw
    big = size * 4
    points, pen = [], None
    for command, numbers in re.findall(r"([MC])([\d. ]+)", draw.TILE):
        n = [float(x) * big / 128 for x in numbers.split()]
        if command == "M":
            pen = tuple(n)
            points.append(pen)
            continue
        for i in range(0, len(n), 6):
            a, b, c = tuple(n[i:i + 2]), tuple(n[i + 2:i + 4]), tuple(n[i + 4:i + 6])
            for k in range(1, 65):
                t = k / 64
                points.append(tuple((1 - t) ** 3 * pen[j] + 3 * (1 - t) ** 2 * t * a[j] + 3 * (1 - t) * t * t * b[j] + t ** 3 * c[j] for j in (0, 1)))
            pen = c
    mask = Image.new("L", (big, big))
    ImageDraw.Draw(mask).polygon(points, fill=255)
    return mask.resize((size, size), Image.Resampling.LANCZOS)


def on_tile(picture, p):
    """A 512 pixel icon: the picture in the outline, with a thin rim."""
    from PIL import Image, ImageChops, ImageFilter
    side = 512
    inner = round(side * 116 / 128)
    art = picture.convert("RGB").resize((inner, inner), Image.Resampling.LANCZOS)
    full = Image.new("RGB", (side, side), p["bg"])
    full.paste(art, ((side - inner) // 2, (side - inner) // 2))
    mask = outline(side)
    rim = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(5)))
    edge = Image.new("RGB", (side, side), pal.mix(p["card"], "#ffffff", 0.35) if p["dark"] else p["border_hi"])
    full = Image.composite(Image.blend(full, edge, 0.55), full, rim)
    full.putalpha(mask)
    return full


def png(picture, size):
    from PIL import Image
    buf = io.BytesIO()
    picture.resize((size, size), Image.Resampling.LANCZOS).save(buf, "PNG", optimize=True)
    return buf.getvalue()


def drawing(text, size):
    """An SVG as a picture. For one name KDE looks at every PNG first and only then at the
    SVGs, whatever their sizes: the small ones have to be PNG like the others."""
    from PyQt6.QtCore import QBuffer, QIODevice
    from PyQt6.QtGui import QImage, QPainter
    from PyQt6.QtSvg import QSvgRenderer
    image = QImage(size * 8, size * 8, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    QSvgRenderer(text.encode()).render(painter)
    painter.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buf, "PNG")
    from PIL import Image
    return png(Image.open(io.BytesIO(bytes(buf.data()))), size)


def fish(p):
    """Our fish on a tile of the theme: on the light one too the tile is dark, or the
    brass would fade into it."""
    from PIL import Image, ImageChops, ImageEnhance
    side = 512
    top, low = (pal.mix(p["card_hi"], "#ffffff", 0.05), pal.mix(p["bg"], "#000000", 0.15)) if p["dark"] else ("#1d4f74", "#0b2c45")
    column = Image.new("RGB", (1, side))
    for y in range(side):
        column.putpixel((0, y), pal.rgb(pal.mix(top, low, y / (side - 1))))
    tile = column.resize((side, side)).convert("RGBA")
    art = Image.open(HERE / "abyss/fish-1024.png").convert("RGBA")
    art = art.crop(art.getbbox())
    k = side * 0.78 / max(art.size)
    art = art.resize((round(art.width * k), round(art.height * k)), Image.Resampling.LANCZOS)
    alpha = art.getchannel("A")
    art = ImageEnhance.Brightness(art.convert("RGB")).enhance(1.15).convert("RGBA")
    art.putalpha(alpha)
    tile.alpha_composite(art, ((side - art.width) // 2, (side - art.height) // 2))
    tile.putalpha(ImageChops.multiply(tile.getchannel("A"), outline(side)))
    return tile


def middle(colours):
    """The median of each channel."""
    return tuple(sorted(c)[len(c) // 2] for c in zip(*colours, strict=True))


def ground_of(picture):
    """The colour behind the subject, from the border of the picture."""
    w = picture.width
    return middle([picture.getpixel(at) for k in range(0, w, 16) for at in ((k, 4), (4, k), (w - 5, k))])


def closer(picture):
    """The square around the subject, with some air: a generated picture leaves it far away."""
    from PIL import Image, ImageChops
    w = picture.width
    ground = ground_of(picture)
    far = ImageChops.difference(picture, Image.new("RGB", picture.size, ground)).split()
    far = ImageChops.lighter(ImageChops.lighter(far[0], far[1]), far[2]).point(lambda v: 255 if v > 70 else 0)
    # not the frame some have on the border, nor a light on the floor: lines with little in them
    edge = w // 24
    grid = far.crop((edge, edge, w - edge, w - edge)).resize((64, 64), Image.Resampling.BOX).point(lambda v: 255 if v > 25 else 0)
    box = grid.getbbox()
    if not box:
        return picture
    box = [edge + v * (w - 2 * edge) / 64 for v in box]
    side = min(w, round(max(box[2] - box[0], box[3] - box[1]) / 0.76))
    left, top = (min(max(0, round((box[i] + box[i + 2] - side) / 2)), w - side) for i in (0, 1))
    return picture.crop((left, top, left + side, top + side))


def take_pictures(name, folder):
    """The originals, at the size that is kept in the repository."""
    from PIL import Image
    kept = HERE / "looks" / name
    kept.mkdir(parents=True, exist_ok=True)
    found = {s: Image.open(folder / (s + ".png")).convert("RGB") for s in SUBJECTS if (folder / (s + ".png")).exists()}
    # side by side in a menu, a ground a little lighter than the others is seen at once
    grounds = {s: ground_of(p) for s, p in found.items()}
    common = middle(grounds.values()) if grounds else ()
    for subject, picture in found.items():
        shift = [a - b for a, b in zip(common, grounds[subject], strict=True)]
        picture = picture.point([max(0, min(255, v + by)) for by in shift for v in range(256)])
        closer(picture).resize((512, 512), Image.Resampling.LANCZOS).save(kept / (subject + ".webp"), quality=88, method=6)
    wall = folder / "wallpaper.png"
    if wall.exists():
        spec = importlib.util.spec_from_file_location("abyss_wallpaper", HERE / "abyss" / "make-wallpaper.py")
        enlarge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(enlarge)
        out = HERE / "wallpapers-looks" / ("SkillFish" + name.capitalize()) / "contents/images/3840x2160.jpg"
        out.parent.mkdir(parents=True, exist_ok=True)
        picture = Image.open(wall).convert("RGB")
        flat = io.BytesIO()              # the outermost pixels of a generated picture are often a line
        picture.crop((8, 0, picture.width - 8, picture.height)).save(flat, "PNG")
        flat.seek(0)
        enlarge.main(flat, out)


def make(name, pictures=None):
    from PIL import Image
    p, title = pal.OWN[name], "SkillFish" + name.capitalize()

    def write(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode() if isinstance(data, str) else data)

    write(HERE / "color-scheme" / (title + ".colors"), scheme(name, p))
    for file, text in look(name).items():
        write(HERE / "look-and-feel" / ("org.skillfish." + name) / file, text)
    write(HERE / "wallpapers-looks" / title / "metadata.json", json.dumps(
        {"KPlugin": {"Authors": [{"Name": "SkillFishOS"}], "Id": title, "License": "CC-BY-SA-4.0", "Name": "SkillFish " + name.capitalize()}}, indent=4) + "\n")
    if pictures:
        take_pictures(name, pictures)
    icons = HERE / "icons" / title
    shutil.rmtree(icons, ignore_errors=True)
    files = drawn(name, p)
    logo = fish(p)
    for size in SIZES:
        data = png(logo, size)
        for icon in draw.FISH_NAMES:
            files[f"{size}x{size}/apps/{icon}.png"] = data
    n = 0
    for subject, wearers in SUBJECTS.items():
        picture = HERE / "looks" / name / (subject + ".webp")
        if not picture.exists():
            continue
        n += 1
        tile = on_tile(Image.open(picture), p)
        for icon in wearers:
            text = files.pop(f"scalable/apps/{icon}.svg")
            files.update({f"{size}x{size}/apps/{icon}.png": drawing(text, size) for size in DRAWN})
        for size in set(SIZES) - set(DRAWN):
            data = png(tile, size)
            for icon in wearers:
                files[f"{size}x{size}/apps/{icon}.png"] = data
    folders = sorted({f.rsplit("/", 1)[0] for f in files}, key=lambda f: (f.startswith("scalable"), int(f.split("x")[0]) if f[0].isdigit() else 0, f))
    write(icons / "index.theme", index(name, p, folders))
    for file, data in files.items():
        write(icons / file, data)
    print(name, len(files), "icons,", n, "of", len(SUBJECTS), "with a picture")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--pictures", type=pathlib.Path)
    parser.add_argument("names", nargs="*", default=[])
    options = parser.parse_args()
    for name in options.names or ("abyss", *THEMES):
        title = "SkillFish" + name.capitalize()
        (HERE / "konsole" / (title + ".colorscheme")).write_bytes(terminal(name, pal.OWN[name]).encode())
        (HERE / "konsole" / (title + ".profile")).write_bytes(profile(name).encode())
        if name in THEMES:
            make(name, options.pictures / name if options.pictures else None)


if __name__ == "__main__":
    main()
