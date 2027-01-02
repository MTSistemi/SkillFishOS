#!/usr/bin/env python3
"""Draw the SkillFish Abyss icons: one tile, one line weight, one glyph per app.

Only what Qt's SVG renderer supports is used: paths, basic shapes and gradients.
No filters, masks or clip paths, which it ignores or leaves blank.
The one exception is the SkillFishOS fish, which stays the picture it is.

Usage: make-icons.py ../icons/SkillFishAbyss   (Pillow is needed for the fish)
"""
import pathlib
import sys

# A squircle: softer than a rounded rectangle, the same outline for every app.
TILE = ("M64 6C108 6 122 20 122 64C122 108 108 122 64 122"
        "C20 122 6 108 6 64C6 20 20 6 64 6Z")

# hue name -> (light, deep)
HUES = {"sea": ("#8ff0df", "#2fb8a6"), "sky": ("#a5d8ff", "#3f8fe0"),
        "violet": ("#d0c2ff", "#8b6cf0"), "amber": ("#ffe0a3", "#e6a13c"),
        "coral": ("#ffc2b3", "#ee6f57"), "lime": ("#d3f5a6", "#7cbf3f"),
        "ice": ("#f4f7fb", "#a9b6c8")}

# Names that carry the fish. "skillfish" is there because a missing "skillfish-x"
# falls back to it, cutting the name at the last dash.
FISH_NAMES = ("skillfishos", "skillfish", "skillfish-menu-button", "start-here-kde", "start-here")

TRASH = ('<path d="{lid}" {s}/><path d="M44 46L48 90Q48.500 97 56 97H72Q79.500 97 80 90L84 46" {s}/>'
         '<path d="M58 60V82M70 60V82" {d}/>')

# The tools of the system itself, the first ones on the panel. Any other program keeps its own icon.
FILES = ("sea", '<path d="M32 47Q32 38 41 38H52Q55 38 57 41L61 47H87Q96 47 96 56V83Q96 92 87 92H41Q32 92 32 83Z" {s}/><path d="M34 61H94" {d}/>')
SETTINGS = ("ice", '<circle cx="64" cy="64" r="22" {s}/><path d="M64 34V40M64 88V94M34 64H40M88 64H94M42.800 42.800L47 47M81 81L85.200 85.200'
            'M85.200 42.800L81 47M47 81L42.800 85.200" {s}/><circle cx="64" cy="64" r="8" {f}/>')
TERMINAL = ("lime", '<rect x="30" y="36" width="68" height="56" rx="10" {s}/><path d="M44 54L54 63L44 72M62 74H80" {s}/>')

# {s} = stroked with the glyph gradient, {f} = filled with it, {d} = dimmed stroke
GLYPHS = {
    "org.kde.dolphin": FILES, "system-file-manager": FILES,
    "preferences-system": SETTINGS, "systemsettings": SETTINGS, "utilities-terminal": TERMINAL,
    "skillfish-control-center": ("sea", '<path d="M64 32a32 32 0 1 1-.1 0Z" {d}/><path d="M41.4 86.6A32 32 0 1 1 86.6 86.6" {s}/>'
                                 '<path d="M64 64L79 47" {s}/><circle cx="64" cy="64" r="6.5" {f}/>'),
    "skillfish-hub": ("sky", '<path d="M38 50H90L94 88Q95 96 87 96H41Q33 96 34 88Z" {s}/><path d="M50 60V46a14 14 0 0 1 28 0V60" {s}/>'),
    "skillfish-ai": ("violet", '<path d="M60 30C62 50 70 58 90 60C70 62 62 70 60 90C58 70 50 62 30 60C50 58 58 50 60 30Z" {f}/>'
                     '<path d="M89 76C90 85 93 88 102 89C93 90 90 93 89 102C88 93 85 90 76 89C85 88 88 85 89 76Z" {f}/>'),
    "skillfish-fan": ("sky", '<path d="M64 56C52 48 52 32 66 29C78 27 80 42 70 56" {s}/><path d="M71 68C84 61 98 69 93 83C89 94 75 89 67 73" {s}/>'
                      '<path d="M57 68C57 83 43 91 33 80C25 71 36 61 54 62" {s}/><circle cx="63.500" cy="64" r="6" {f}/>'),
    "skillfish-tuner": ("amber", '<path d="M42 34V94M64 34V94M86 34V94" {d}/><path d="M42 72V94M64 52V94M86 78V94" {s}/>'
                        '<circle cx="42" cy="68" r="8.500" {f}/><circle cx="64" cy="48" r="8.500" {f}/><circle cx="86" cy="74" r="8.500" {f}/>'),
    "skillfish-profili": ("amber", '<path d="M34 46H94M34 64H94M34 82H94" {d}/><path d="M34 46H52M34 64H74M34 82H60" {s}/>'
                          '<circle cx="54" cy="46" r="8" {f}/><circle cx="76" cy="64" r="8" {f}/><circle cx="62" cy="82" r="8" {f}/>'),
    "skillfish-monitor": ("lime", '<path d="M30 66H46L55 42L69 88L79 58L84 66H98" {s}/>'),
    "skillfish-hud": ("lime", '<path d="M34 48V40Q34 34 40 34H48M80 34H88Q94 34 94 40V48M94 80V88Q94 94 88 94H80M48 94H40Q34 94 34 88V80" {s}/>'
                      '<path d="M50 56H70M50 72H78" {s}/>'),
    "skillfish-info": ("sky", '<circle cx="64" cy="64" r="32" {s}/><path d="M64 62V79" {s}/><circle cx="64" cy="48.500" r="4.800" {f}/>'),
    "skillfish-kernel": ("violet", '<rect x="44" y="44" width="40" height="40" rx="9" {s}/><rect x="57" y="57" width="14" height="14" rx="4" {f}/>'
                         '<path d="M55 32V40M73 32V40M55 88V96M73 88V96M32 55H40M32 73H40M88 55H96M88 73H96" {s}/>'),
    "skillfishos-kernel": ("violet", '<rect x="40" y="40" width="48" height="48" rx="11" {s}/><path d="M67 50L56 66H71L61 79" {s}/>'
                           '<path d="M55 30V36M73 30V36M55 92V98M73 92V98" {s}/>'),
    "skillfish-remote": ("sky", '<path d="M32 55Q64 27 96 55" {d}/><path d="M43 68Q64 50 85 68" {s}/><circle cx="64" cy="84" r="7" {f}/>'),
    "skillfish-snapshots": ("coral", '<path d="M38 48A31 31 0 1 1 33 66" {s}/><path d="M37 32V49H54" {s}/><path d="M64 49V66L75 73" {s}/>'),
    "skillfish-theme": ("coral", '<path d="M64 32C45 32 32 46 32 64C32 82 46 96 63 96C70 96 71 90 68 86C64 80 68 74 75 74H84C92 74 96 69 96 62C96 45 82 32 64 32Z" {s}/>'
                        '<circle cx="50" cy="56" r="4.800" {f}/><circle cx="65" cy="47" r="4.800" {f}/><circle cx="80" cy="56" r="4.800" {f}/>'),
    "skillfish-menu": ("ice", '<path d="M36 46H92M36 64H92M36 82H70" {s}/>'),
    "skillfish-base": ("ice", '<path d="M64 34L96 50L64 66L32 50Z" {s}/><path d="M32 65L64 81L96 65" {s}/><path d="M32 80L64 96L96 80" {d}/>'),
    "skillfish-console": ("sea", '<rect x="30" y="36" width="68" height="46" rx="9" {s}/><path d="M50 96H78" {s}/>'
                          '<path d="M50 53V65M44 59H56" {s}/><circle cx="74" cy="63" r="4" {f}/><circle cx="82" cy="55" r="4" {f}/>'),
    "skillfish-giochi": ("sea", '<path d="M46 44H82C95 44 99 58 100 72C101 86 91 91 84 82L78 75H50L44 82C37 91 27 86 28 72C29 58 33 44 46 44Z" {s}/>'
                         '<path d="M49 53V65M43 59H55" {s}/><circle cx="75" cy="63" r="4" {f}/><circle cx="83" cy="55" r="4" {f}/>'),
    "skillfish-emulators": ("amber", '<path d="M42 32H86Q92 32 92 38V84L82 96H46L36 84V38Q36 32 42 32Z" {s}/><path d="M50 48H78M50 62H78" {s}/>'
                            '<path d="M57 80H71" {d}/>'),
    "skillfish-emudeck": ("amber", '<path d="M64 28V52M54 43L64 53L74 43" {s}/><path d="M46 62H82C93 62 97 71 98 80C99 92 90 97 84 90L79 85H49L44 90C38 97 29 92 30 80C31 71 35 62 46 62Z" {s}/>'),
    "skillfish-installer": ("sea", '<path d="M64 32V72M48 57L64 73L80 57" {s}/><path d="M34 74V86Q34 94 42 94H86Q94 94 94 86V74" {s}/>'),
    "skillfish-iso-mount": ("ice", '<circle cx="64" cy="64" r="32" {s}/><circle cx="64" cy="64" r="8" {s}/><path d="M64 44A20 20 0 0 1 84 64" {d}/>'),
    "skillfish-vaapi-encoder": ("coral", '<rect x="30" y="40" width="68" height="48" rx="10" {s}/><path d="M57 53L76 64L57 75Z" {f}/>'),
    "skillfishos-archive-keyring": ("amber", '<circle cx="50" cy="64" r="16" {s}/><path d="M66 64H98V77M84 64V74" {s}/>'),
}

# Folders: the glyph sits on the front leaf, drawn in a 40x40 box centred on 64,74.
PLACES = {
    "folder": "",
    "user-home": '<path d="M48 74L64 60L80 74M53 72V88H75V72" {s}/>',
    "user-desktop": '<rect x="48" y="61" width="32" height="21" rx="4" {s}/><path d="M57 90H71" {s}/>',
    "folder-documents": '<path d="M52 64H76M52 74H76M52 84H67" {s}/>',
    "folder-download": '<path d="M64 60V79M55 71L64 80L73 71M52 88H76" {s}/>',
    "folder-music": '<path d="M58 84V63L76 60V81" {s}/><circle cx="54" cy="84" r="4.500" {f}/><circle cx="72" cy="81" r="4.500" {f}/>',
    "folder-pictures": '<path d="M47 86L58 72L66 81L71 76L81 86Z" {s}/><circle cx="73" cy="64" r="3.800" {f}/>',
    "folder-videos": '<path d="M56 62L76 74L56 86Z" {f}/>',
    "folder-games": '<path d="M50 74a8 8 0 0 1 8 -8H70a8 8 0 0 1 8 8V82a5 5 0 0 1 -9 3L66 81H62L59 85a5 5 0 0 1 -9 -3Z" {s}/>',
    "folder-publicshare": '<circle cx="64" cy="66" r="6" {s}/><path d="M50 88C52 78 76 78 78 88" {s}/>',
    "folder-templates": '<rect x="49" y="60" width="30" height="28" rx="4" {s}/><path d="M49 70H79M59 70V88" {s}/>',
    "folder-remote": '<path d="M50 72Q64 58 78 72" {s}/><circle cx="64" cy="82" r="4.500" {f}/>',
}


def icon(hue, glyph):
    light, deep = HUES[hue]
    s = 'fill="none" stroke="url(#g)" stroke-width="6.500" stroke-linecap="round" stroke-linejoin="round"'
    d = s.replace('stroke="url(#g)"', 'stroke="%s" stroke-opacity="0.260"' % light)
    body = glyph.format(s=s, d=d, f='fill="url(#g)"')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<defs>
<linearGradient id="t" gradientUnits="userSpaceOnUse" x1="64" y1="6" x2="64" y2="122"><stop offset="0" stop-color="#2a303b"/><stop offset="1" stop-color="#11141a"/></linearGradient>
<radialGradient id="l" gradientUnits="userSpaceOnUse" cx="64" cy="118" r="80"><stop offset="0" stop-color="{deep}" stop-opacity="0.200"/><stop offset="1" stop-color="{deep}" stop-opacity="0"/></radialGradient>
<linearGradient id="e" gradientUnits="userSpaceOnUse" x1="64" y1="6" x2="64" y2="122"><stop offset="0" stop-color="#ffffff" stop-opacity="0.300"/><stop offset="0.500" stop-color="#ffffff" stop-opacity="0.060"/><stop offset="1" stop-color="#ffffff" stop-opacity="0.030"/></linearGradient>
<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="44" y1="28" x2="84" y2="100"><stop offset="0" stop-color="{light}"/><stop offset="1" stop-color="{deep}"/></linearGradient>
</defs>
<path d="{TILE}" fill="url(#t)"/><path d="{TILE}" fill="url(#l)"/><path d="{TILE}" fill="none" stroke="url(#e)" stroke-width="1.500"/>
{body}
</svg>
'''


def folder(glyph):
    s = 'fill="none" stroke="url(#g)" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<defs>
<linearGradient id="b" gradientUnits="userSpaceOnUse" x1="64" y1="22" x2="64" y2="70"><stop offset="0" stop-color="#2fb8a6"/><stop offset="1" stop-color="#1b6f69"/></linearGradient>
<linearGradient id="t" gradientUnits="userSpaceOnUse" x1="64" y1="42" x2="64" y2="108"><stop offset="0" stop-color="#3a424f"/><stop offset="1" stop-color="#1c212a"/></linearGradient>
<linearGradient id="e" gradientUnits="userSpaceOnUse" x1="64" y1="42" x2="64" y2="108"><stop offset="0" stop-color="#ffffff" stop-opacity="0.340"/><stop offset="0.500" stop-color="#ffffff" stop-opacity="0.060"/><stop offset="1" stop-color="#ffffff" stop-opacity="0.030"/></linearGradient>
<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="50" y1="56" x2="78" y2="92"><stop offset="0" stop-color="#8ff0df"/><stop offset="1" stop-color="#2fb8a6"/></linearGradient>
</defs>
<path d="M12 34Q12 22 24 22H46Q51 22 54 26L59 32H104Q116 32 116 44V70H12Z" fill="url(#b)"/>
<path d="M12 54Q12 42 24 42H104Q116 42 116 54V94Q116 106 104 106H24Q12 106 12 94Z" fill="url(#t)"/>
<path d="M12.700 54Q12.700 42.700 24 42.700H104Q115.300 42.700 115.300 54V94Q115.300 105.300 104 105.300H24Q12.700 105.300 12.700 94Z" fill="none" stroke="url(#e)" stroke-width="1.500"/>
{glyph.format(s=s, f='fill="url(#g)"')}
</svg>
'''


# Extra system icons on the same tile.
SYSTEM = {
    "user-trash": ("ice", TRASH.replace("{lid}", "M38 46H90")),
    "user-trash-full": ("coral", TRASH.replace("{lid}", "M38 46H90M52 34L58 30H70L76 34")),
    "computer": ("ice", '<rect x="32" y="36" width="64" height="42" rx="8" {s}/><path d="M50 94H78M64 80V92" {s}/>'),
    "drive-harddisk": ("ice", '<rect x="32" y="42" width="64" height="44" rx="10" {s}/><path d="M46 70H64" {s}/><circle cx="82" cy="70" r="4.500" {f}/>'),
    "drive-removable-media": ("sky", '<rect x="42" y="30" width="44" height="68" rx="10" {s}/><path d="M56 46H72" {s}/><circle cx="64" cy="80" r="4.500" {f}/>'),
}

# Other names the desktop asks for, answered with an icon we have.
ALIASES = {
    "inode-directory": "folder", "folder-open": "folder", "user-bookmarks": "folder-documents",
    "folder-html": "folder", "folder-network": "folder-remote", "folder-image": "folder-pictures",
    "folder-video": "folder-videos", "folder-sound": "folder-music", "folder-downloads": "folder-download",
    "drive-harddisk-root": "drive-harddisk", "drive-removable-media-usb": "drive-removable-media",
}


# The same places up to 24 pixels (side bar of the file manager, panel): a dark folder with
# a drawing in it is a smudge there, so they are lines on a 22x22 sheet. The colour is the
# accent of the desktop, and KDE turns it into the colour of the words on a selected row.
SMALL = {
    "folder": "M3 6.500Q3 5 4.500 5H8.500L10.500 7H17.500Q19 7 19 8.500V15.500Q19 17 17.500 17H4.500Q3 17 3 15.500Z",
    "user-home": "M3.500 11L11 4L18.500 11M6 9.500V17.500H16V9.500",
    "user-desktop": "M4.500 4.500H17.500Q19 4.500 19 6V13Q19 14.500 17.500 14.500H4.500Q3 14.500 3 13V6Q3 4.500 4.500 4.500ZM7.500 17.500H14.500",
    "folder-documents": "M5.500 3.500H12.500L16.500 7.500V18.500H5.500ZM8.500 11H13.500M8.500 14.500H13.500",
    "folder-download": "M11 4V13M7 9.500L11 13.500L15 9.500M4.500 17.500H17.500",
    "folder-music": "M8 15.500V5.500L16.500 4V14M8 15.500A2 2 0 1 1 4 15.500A2 2 0 1 1 8 15.500M16.500 14A2 2 0 1 1 12.500 14A2 2 0 1 1 16.500 14",
    "folder-pictures": "M4.500 4.500H17.500Q19 4.500 19 6V16Q19 17.500 17.500 17.500H4.500Q3 17.500 3 16V6Q3 4.500 4.500 4.500ZM5.500 15L9 10.500L11.500 13L14 10L16.500 13.500",
    "folder-videos": "M4.500 4.500H17.500Q19 4.500 19 6V16Q19 17.500 17.500 17.500H4.500Q3 17.500 3 16V6Q3 4.500 4.500 4.500ZM9.500 8.500V13.500L13.500 11Z",
    "folder-games": "M7 6.500H15C17.500 6.500 18.500 9.500 18.700 12.500C18.900 15.800 16.500 16.500 15 14.800L13.700 13.300H8.300L7 14.800C5.500 16.500 3.100 15.800 3.300 12.500C3.500 9.500 4.500 6.500 7 6.500ZM8 8.500V11.500M6.500 10H9.500M14.500 10V10.100",
    "folder-publicshare": "M14 7.500A3 3 0 1 1 8 7.500A3 3 0 1 1 14 7.500M4.500 18C5 12.500 17 12.500 17.500 18",
    "folder-templates": "M5.500 4H16.500Q18 4 18 5.500V16.500Q18 18 16.500 18H5.500Q4 18 4 16.500V5.500Q4 4 5.500 4ZM4 8.500H18M9 8.500V18",
    "folder-remote": "M3.500 9Q11 2.500 18.500 9M6.800 12.800Q11 9 15.200 12.800M11 17V17.100",
    "user-trash": "M4 6H18M8.500 6V3.800H13.500V6M5.800 6L6.800 18H15.200L16.200 6",
    "user-trash-full": "M4 6H18M8.500 6V3.800H13.500V6M5.800 6L6.800 18H15.200L16.200 6M9.300 9.500V14.500M12.700 9.500V14.500",
    "computer": "M4.500 4H17.500Q19 4 19 5.500V12.500Q19 14 17.500 14H4.500Q3 14 3 12.500V5.500Q3 4 4.500 4ZM7.500 18H14.500M11 14V18",
    "drive-harddisk": "M5 5.500H17Q19 5.500 19 7.500V14.500Q19 16.500 17 16.500H5Q3 16.500 3 14.500V7.500Q3 5.500 5 5.500ZM6.500 13H10.500M15.500 13V13.100",
    "drive-removable-media": "M8 3.500H14Q16 3.500 16 5.500V16.500Q16 18.500 14 18.500H8Q6 18.500 6 16.500V5.500Q6 3.500 8 3.500ZM9.500 7H12.500M11 15V15.100",
}


def small(path, accent="#2fb8a6"):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 22 22">
<defs><style type="text/css" id="current-color-scheme">.ColorScheme-Accent {{ color:{accent}; }}</style></defs>
<path class="ColorScheme-Accent" d="{path}" fill="none" stroke="currentColor" stroke-width="1.600" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
'''


def fish(out, art):
    """The SkillFishOS fish, as it is, on the dark tile."""
    import io

    from PIL import Image, ImageEnhance
    from PIL.Image import Resampling

    tile_png = art / "tile-1024.png"           # the empty tile of icon(), rendered once
    pesce = Image.open(art / "fish-1024.png").convert("RGBA")
    pesce = pesce.crop(pesce.getbbox())
    side = 1024 * 0.78 / max(pesce.size)
    pesce = pesce.resize((round(pesce.width * side), round(pesce.height * side)), Resampling.LANCZOS)
    alpha = pesce.getchannel("A")              # a little lighter, to stand out on graphite
    pesce = ImageEnhance.Brightness(pesce.convert("RGB")).enhance(1.15).convert("RGBA")
    pesce.putalpha(alpha)
    tile = Image.open(tile_png).convert("RGBA")
    tile.alpha_composite(pesce, ((1024 - pesce.width) // 2, (1024 - pesce.height) // 2))
    for size in (22, 32, 48, 64, 128, 256, 512):
        folder_ = out / f"{size}x{size}" / "apps"
        folder_.mkdir(parents=True, exist_ok=True)
        buf = io.BytesIO()
        tile.resize((size, size), Resampling.LANCZOS).save(buf, "PNG", optimize=True)
        for name in FISH_NAMES:
            (folder_ / f"{name}.png").write_bytes(buf.getvalue())
    return len(FISH_NAMES)


def main():
    out = pathlib.Path(sys.argv[1])
    apps, places, little = out / "scalable" / "apps", out / "scalable" / "places", out / "22x22" / "places"
    for d in (apps, places, little):
        d.mkdir(parents=True, exist_ok=True)

    def write(path, text):
        path.write_text(text, encoding="utf-8", newline="\n")

    for name, (hue, glyph) in GLYPHS.items():
        write(apps / (name + ".svg"), icon(hue, glyph))
    for name, (hue, glyph) in SYSTEM.items():
        write(places / (name + ".svg"), icon(hue, glyph))
    for name, glyph in PLACES.items():
        write(places / (name + ".svg"), folder(glyph))
    for name, path in SMALL.items():
        write(little / (name + ".svg"), small(path))
    for name, same in ALIASES.items():
        for where in (places, little):
            write(where / (name + ".svg"), (where / (same + ".svg")).read_text(encoding="utf-8"))
    n = fish(out, pathlib.Path(__file__).resolve().parent)
    print(len(GLYPHS) + len(SYSTEM) + len(PLACES) + len(ALIASES) + n, "names")


if __name__ == "__main__":
    main()
