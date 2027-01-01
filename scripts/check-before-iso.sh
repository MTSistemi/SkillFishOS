#!/bin/bash
# Full check before generating the ISOs.
#
# Checks the REAL ARTEFACTS on the board (installed files, .deb contents, text
# rendered by the apps), not what the repo says should be there.
# Today three checks out of four were green on broken stuff, always because they
# were looking at the wrong thing: flatpak as root instead of as the user, icons
# with the wrong theme, the conky service launched by hand instead of from the
# login. Here we look at the result.
PASS=0; FAIL=0; WARN=0
ok()   { printf '  \033[32mOK\033[0m   %s\n' "$1"; PASS=$((PASS+1)); }
ko()   { printf '  \033[31mNO\033[0m   %s\n' "$1"; FAIL=$((FAIL+1)); }
warn() { printf '  \033[33m??\033[0m   %s\n' "$1"; WARN=$((WARN+1)); }
sec()  { printf '\n\033[1m== %s\033[0m\n' "$1"; }

U=skillfish; UID_N=$(id -u $U 2>/dev/null || echo 1000)
# QT_QPA_PLATFORM=offscreen: without it Qt tries xcb, finds no display and
# ABORTS - the test died instead of giving a result.
AS="sudo -u $U env XDG_RUNTIME_DIR=/run/user/$UID_N QT_QPA_PLATFORM=offscreen"

sec "1. The apps compile and are translated"
python3 - <<'PY'
import ast, io, re, sys
ph = lambda s: re.findall(r'%(?:\d+\$)?[-+ #0]*[\d.*]*[a-zA-Z%]', s)
apps = ["tuner", "hub", "ai-panel", "kernel-manager", "monitor", "remote-manager"]
paths = {"ai-panel": "/usr/local/bin/skillfish-ai-panel",
         "remote-manager": "/usr/local/bin/skillfish-remote-manager"}
for a in apps:
    p = paths.get(a, "/usr/local/bin/skillfish-" + a)
    try:
        src = io.open(p, encoding="utf-8").read(); t = ast.parse(src)
    except FileNotFoundError:
        print("  \033[33m??\033[0m   %s: not installed" % a); continue
    except SyntaxError as e:
        print("  \033[31mNO\033[0m   %s: DOES NOT COMPILE (%s)" % (a, e)); continue
    D = {}
    for n in ast.walk(t):
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict):
            for tg in n.targets:
                if isinstance(tg, ast.Name) and tg.id in ("PL", "UK"):
                    D[tg.id] = {k.value: v.value for k, v in zip(n.value.keys, n.value.values)
                                if isinstance(k, ast.Constant) and isinstance(v, ast.Constant)}
    C = [n for n in ast.walk(t) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
         and n.func.id == "L" and len(n.args) == 2]
    dyn = [n.lineno for n in C if not all(isinstance(x, ast.Constant) for x in n.args)]
    ks = {n.args[1].value for n in C if isinstance(n.args[1], ast.Constant)}
    miss = [k for k in ks for d in ("PL", "UK") if k not in D.get(d, {})]
    bad  = [k for k in ks for d in ("PL", "UK") if k in D.get(d, {}) and ph(D[d][k]) != ph(k)]
    if dyn or miss or bad:
        print("  \033[31mNO\033[0m   %-16s formatted=%s  without pl/uk=%d  wrong placeholders=%d"
              % (a, dyn or "-", len(miss), len(bad)))
    else:
        print("  \033[32mOK\033[0m   %-16s %3d keys, pl+uk complete, none formatted" % (a, len(ks)))
PY

sec "2. Menu entries: base in English, translations present"
for f in /usr/share/applications/os.skillfish.*.desktop /usr/share/applications/skillfish-info.desktop; do
    [ -f "$f" ] || continue
    b=$(basename "$f")
    if ! desktop-file-validate "$f" >/dev/null 2>&1; then
        ko "$b not valid: $(desktop-file-validate "$f" 2>&1 | head -1 | cut -c1-110)"; continue
    fi
    it=$(grep -c '^\(Name\|Comment\|GenericName\)\[it\]=' "$f")
    pl=$(grep -c '^\(Name\|Comment\|GenericName\)\[pl\]=' "$f")
    uk=$(grep -c '^\(Name\|Comment\|GenericName\)\[uk\]=' "$f")
    itl=$(grep -E '^(Name|Comment|GenericName)=' "$f" | grep -cE '\b(Regola|Mostra|Accendi|Monta|Grafici|Sfoglia|Scegli|Installa|Attiva)\b')
    if [ "$itl" -gt 0 ]; then ko "$b has the BASE field in Italian"
    elif [ "$pl" -eq 0 ] || [ "$uk" -eq 0 ]; then warn "$b without pl/uk (it=$it pl=$pl uk=$uk)"
    else ok "$b (it=$it pl=$pl uk=$uk)"; fi
done

sec "3. Icons - with the ACTIVE theme, not with breeze"
TEMA=$($AS grep -m1 '^Theme=' /home/$U/.config/kdeglobals 2>/dev/null | cut -d= -f2)
[ -n "$TEMA" ] && ok "active theme: $TEMA" || warn "cannot read the active theme"
if [ -e /usr/share/icons/SkillFishSteampunk/icon-theme.cache ]; then
    ko "there is an icon-theme.cache in the steampunk theme: it empties the panel icons, remove it"
else
    ok "no icon-theme.cache in the steampunk theme (as it should be)"
fi
$AS python3 - "$TEMA" <<'PY'
import sys
try:
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui import QIcon
except Exception as e:
    print("  \033[33m??\033[0m   cannot test the icons: %s" % e); sys.exit()
a = QApplication(["x"]); QIcon.setThemeSearchPaths(["/usr/share/icons"])
QIcon.setThemeName(sys.argv[1] or "SkillFishSteampunk")
def px(n):
    p = QIcon.fromTheme(n).pixmap(48, 48); im = p.toImage()
    return sum(1 for y in range(im.height()) for x in range(im.width())
               if im.pixelColor(x, y).alpha() > 0)
hub, disc, logo = px("skillfish-hub"), px("plasmadiscover"), px("skillfishos")
if hub == 0:            print("  \033[31mNO\033[0m   skillfish-hub does not resolve")
elif hub == disc != 0:  print("  \033[32mOK\033[0m   skillfish-hub identical to plasmadiscover (%d px)" % hub)
else:                   print("  \033[33m??\033[0m   skillfish-hub %d px, plasmadiscover %d px" % (hub, disc))
print("  \033[32mOK\033[0m   the skillfishos logo stays different (%d px)" % logo if logo != hub
      else "  \033[31mNO\033[0m   the Hub still uses the generic logo")
PY

sec "4. HUD"
[ -x /usr/local/bin/skillfish-hud ] && ok "skillfish-hud installed and executable" || ko "skillfish-hud is missing"
grep -q 'skillfish-hud-config' /usr/local/bin/skillfish-hud 2>/dev/null \
    && ok "it relies on the generator: works outside the BC-250 too" || ko "does not call skillfish-hud-config: outside the BC-250 it shows only a dot"
E=$(grep -m1 '^Exec=' /etc/skel/.config/autostart/skillfish-conky.desktop 2>/dev/null)
case "$E" in
    "Exec=/usr/local/bin/skillfish-hud") ok "autostart: absolute path, no quoting" ;;
    *'$HOME'*) ko "autostart still quotes \$HOME: it will not be expanded" ;;
    *) warn "autostart: $E" ;;
esac
/usr/local/bin/skillfish-is-bc250 >/dev/null 2>&1 \
    && ok "this is a BC-250: the HUD must start here" \
    || warn "this does not look like a BC-250"

sec "5. Panel and skel"
L=$(grep -m1 'launchers=' /etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc 2>/dev/null)
case "$L" in
    *os.skillfish.hub.desktop*) ok "skel: our Hub is in the panel" ;;
    *discover*) ko "skel: Discover is still in the panel" ;;
    *) warn "skel: $L" ;;
esac
grep -q 'discover' <<<"$L" && ko "skel: Discover still present" || ok "skel: no reference to Discover"

sec "6. Emulators"
for f in /usr/local/share/skillfish/install-emudeck.sh /usr/local/share/skillfish/install-emulators.sh; do
    [ -x "$f" ] && ok "$(basename $f) installed" || ko "$(basename $f) is missing"
    bash -n "$f" 2>/dev/null && ok "$(basename $f) syntax ok" || ko "$(basename $f) syntax error"
done
for d in emudeck emulators; do
    f=/usr/share/applications/os.skillfish.$d.desktop
    if [ -f "$f" ]; then
        grep -q 'Categories=.*Game' "$f" && ok "os.skillfish.$d in the Games menu" || ko "os.skillfish.$d outside Games"
    else ko "os.skillfish.$d.desktop is missing"; fi
done

sec "7. .deb packages"
# CAUTION: this section looked in /tmp/debs/out and /tmp/newdebs/out, which are
# the folders of the OLD build scripts. After a reboot /tmp is empty: the loop
# found no files, skipped everything and the summary still said "nessun errore".
# Eleven checks gone silently.
# Now the folders are searched for, and if there is NO package at all it is an
# error, not a reason to keep quiet.
DEBDIR=""
for d in /root/debs-new/out /tmp/sfx-debs/out /tmp/debs/out /tmp/newdebs/out; do
    [ -d "$d" ] && ls "$d"/*.deb >/dev/null 2>&1 && { DEBDIR="$d"; break; }
done
if [ -z "$DEBDIR" ]; then
    ko "no .deb found: build again with scripts/build-debs-ci.sh before making the ISOs"
else
    ok "packages in $DEBDIR"
    for d in "$DEBDIR"/*.deb; do
        n=$(basename "$d")
        dpkg-deb -I "$d" >/dev/null 2>&1 && ok "$n readable ($(du -h "$d" | cut -f1))" || ko "$n corrupt"
    done
    # the listing goes to a file: with `dpkg-deb -c | grep -q` grep closes the
    # pipe at the first match and dpkg-deb dies of SIGPIPE, giving false
    # negatives
    T=$(ls "$DEBDIR"/skillfish-tuner_*.deb 2>/dev/null | head -1)
    if [ -n "$T" ]; then
        dpkg-deb -c "$T" > /tmp/vpi.$$ 2>/dev/null
        grep -qF 'usr/local/bin/skillfish-hud' /tmp/vpi.$$ \
            && ok "skillfish-hud is inside skillfish-tuner" || ko "skillfish-hud is NOT in the package"
        grep -qF 'tuner-presets.json' /tmp/vpi.$$ \
            && ok "tuner-presets.json is in the package" || ko "tuner-presets.json is missing"
        grep -qF 'Wydajność' <(dpkg-deb --fsys-tarfile "$T" | tar -xO ./usr/share/skillfish/tuner-presets.json 2>/dev/null) \
            && ok "Polish diacritics in the presets" || ko "Polish diacritics lost"
        rm -f /tmp/vpi.$$
    else ko "skillfish-tuner not built"; fi

    H=$(ls "$DEBDIR"/skillfish-hub_*.deb 2>/dev/null | head -1)
    if [ -n "$H" ]; then
        dpkg-deb -c "$H" > /tmp/vpi.$$ 2>/dev/null
        N=$(grep -c 'skillfish-hub\.\(png\|svg\)' /tmp/vpi.$$)
        [ "$N" -ge 4 ] && ok "Hub icons in the package ($N files)" || ko "only $N Hub icons in the package"
        rm -f /tmp/vpi.$$
        # the fix that made every flatpak installation fail
        dpkg-deb --fsys-tarfile "$H" | tar -xO ./usr/local/bin/skillfish-hub 2>/dev/null \
            | grep -qF '"--system", "flathub"' \
            && ok "Hub: flatpak installs give the scope" \
            || ko "Hub: --system is missing, no flatpak install would work"
    else ko "skillfish-hub not built"; fi

    # changelog and copyright, mandatory under Debian Policy
    senza=0
    for d in "$DEBDIR"/*.deb; do
        p=$(dpkg-deb -f "$d" Package)
        dpkg-deb -c "$d" > /tmp/vpi.$$ 2>/dev/null
        grep -qF "usr/share/doc/$p/changelog.Debian.gz" /tmp/vpi.$$ || senza=$((senza+1))
        grep -qF "usr/share/doc/$p/copyright" /tmp/vpi.$$ || senza=$((senza+1))
        rm -f /tmp/vpi.$$
    done
    [ "$senza" = 0 ] && ok "all packages have a changelog and a copyright" \
                     || ko "$senza mandatory documents missing"
fi

sec "8. Version and brand"
grep -m1 PRETTY_NAME /etc/os-release
for f in /etc/os-release /etc/lsb-release /etc/issue; do
    [ -f "$f" ] && printf '  %-20s %s\n' "$(basename $f)" "$(grep -m1 -oE '26\.[0-9.]+' $f | head -1)"
done

sec "9. Calamares"
# The active branding is READ from settings.conf instead of assumed: I was
# looking in skillfishos/, but the one in use is eggs/ and the skillfish/ folder
# holds an old Italian version that is never shown.
BR=$(grep -m1 "^branding:" /etc/calamares/settings.conf | cut -d: -f2 | tr -d " ")
ok "active branding: $BR"

# THE SOURCE, not just the result.
# eggs REGENERATES /etc/calamares/branding/*/show.qml at every produce, taking
# it from its own addons. Checking only the generated file says nothing about
# what will end up in the ISO: it is the mistake that cost us two rebuilt
# images, with a Polish install and the slides in Italian.
n_sorg=0
for f in /usr/lib/penguins-eggs/addons/*/theme/calamares/branding/show.qml; do
    [ -f "$f" ] || continue
    n_sorg=$((n_sorg + 1))
    if grep -q 'Qt.locale()' "$f"; then
        ok "multilingual eggs source: $(basename "$(dirname "$(dirname "$(dirname "$(dirname "$f")")")")")"
    else
        ko "eggs source with a FIXED LANGUAGE: $f — produce will put it back into the ISO"
    fi
done
[ "$n_sorg" -gt 0 ] || ko "no show.qml found in the eggs addons: produce will use its own"

S=/etc/calamares/branding/$BR/show.qml
if [ -f "$S" ]; then
    grep -q 'Qt.locale()' "$S" && ok "multilingual slideshow (reads the chosen language)" || ko "slideshow with a fixed language"
    for l in it pl uk en; do
        grep -q "\"$l\":" "$S" && ok "  slides in $l" || ko "  slides in $l missing"
    done
else warn "show.qml not found in $S"; fi

printf '\n\033[1m== 10. Board files that must not end up in the image ==\033[0m\n'
# The image is built from the live system: everything on the board ends up in it.
# Here we list what has to be removed BEFORE produce.
n=$(find /usr/local/bin /usr/share/skillfish /etc/calamares /etc/skillfish \
      \( -name '*.bak' -o -name '*.bak.*' -o -name '*.bak-*' -o -name '*.skfbak' -o -name '*~' -o -name '*.pre-respin' -o -name '*.dpkg-old' -o -name '*.dpkg-new' \) \
      2>/dev/null | wc -l)
if [ "$n" = 0 ]; then
    ok "no leftover files on the board"
else
    ko "$n leftover files: they would end up in the image everyone gets"
    find /usr/local/bin /usr/share/skillfish /etc/calamares /etc/skillfish \
      \( -name '*.bak' -o -name '*.bak.*' -o -name '*.bak-*' -o -name '*.skfbak' -o -name '*~' -o -name '*.pre-respin' -o -name '*.dpkg-old' -o -name '*.dpkg-new' \) \
      2>/dev/null | head -12 | sed 's/^/       /'
fi

# The slideshow must re-read the language when it starts, not when the component
# is created: that was why it always came out in English.
for f in /usr/lib/penguins-eggs/addons/*/theme/calamares/branding/show.qml; do
    [ -f "$f" ] || continue
    grep -q 'presentation.lang = ' "$f" \
      && ok "slideshow: reads the language again in onActivate()" \
      || ko "slideshow: language read only once, it will stay in English"
done

grep -q '^  auto)' /usr/local/bin/skillfish-acpi-pstates 2>/dev/null \
  && ok "skillfish-acpi-pstates has the auto mode" \
  || ko "skillfish-acpi-pstates without the auto mode: Generic will ship the BC-250 table"

grep -q 'skillfish-dashboard-stop' /etc/systemd/system/skillfish-dashboard.service 2>/dev/null \
  && ok "dashboard stop is in a script" \
  || ko "ExecStopPost still inside the unit: the dashboard will stay in failed"

printf '\n\033[1m== SUMMARY ==\033[0m\n'
printf '  passed %d   failed %d   to check %d\n' "$PASS" "$FAIL" "$WARN"
[ "$FAIL" -eq 0 ] && echo "  No blocking errors." || echo "  THERE ARE ERRORS: do not make the ISOs before fixing them."
