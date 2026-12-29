# -*- coding: utf-8 -*-
u"""The ISO boot menu: in English, and with entries that actually do something.

Opening 26.06.5 turned up three things on the very first screen anyone sees,
before any language choice:

1. THE TITLE WAS IN ITALIAN - "SkillFishOS - gioca e impara Linux" - and next
   to it was a Spanish line, "Linea de Comando de GRUB", left over from the
   original theme. The project rule is that base text and fallback are always
   in English: this is the most obvious case of all, because it comes before
   the user can even choose.
   ⚠️ The attribution to Quirinux / Charlie Martinez in the comments STAYS: the
   theme derives from his work, and removing it to tidy up would be wrong.

2. "SAFE MODE" AND "TEXT MODE" WERE EXACT COPIES of the normal entry: the same
   boot line, byte for byte. Someone with a black screen picks Safe Mode, gets
   the same black screen and concludes the ISO is broken. On the Generic
   edition, which ends up on unknown hardware, it is the most needed entry.

3. THE LIVE SYSTEM DID NOT RUN WITH THE PARAMETERS OF THE INSTALLED SYSTEM.
   Someone trying the live before installing was trying a different machine
   from the one they would take home: no mitigations=off, no
   split_lock_detect=off.
   ⚠️ I do NOT add ttm.pages_limit to the live: it is calculated on the 7.5 GB
   of the BC-250, and the Generic reads the same line and may land on a PC
   with 4 GB. A GTT limit larger than the RAM is no gift.

And a fourth, from issue #53 (20/08/2026): THE MENU DID NOT SAY WHICH MACHINE
THE IMAGE IS FOR. Both editions were called "SkillFishOS Live/Installation",
identical. Someone who downloads the BC-250 one and puts it in a normal PC sees
the menu, chooses, and ends up on a black screen: the kernel is built for that
board and boots nowhere else. From outside it looks like a broken ISO.
The menu is the LAST point where we can still tell them - after it there is
nothing left to read - and it costs one line of text. See section 5.

And a fifth, again from #53 and tested on Proxmox on 24/08/2026: SECURE BOOT.
On a normal PC, which ships with it enabled, the image DOES NOT BOOT. The shim
signed by Debian loads GRUB, GRUB tries to load our kernel, and the kernel is
not signed by anyone the firmware knows:

    Verification failed: Security Policy Violation
    error: bad shim loader signature.
    error: you need to load the kernel first.
    Failed to boot both default and fallback entries.

Tested with two identical machines one switch apart, on the Proxmox
192.168.5.102: 953 with Secure Boot on stops there, 954 with Secure Boot off
reaches the desktop. Same for both 26.06.4 and 26.06.5.
The BC-250 has no Secure Boot: that is why the fault only shows on normal PCs,
which is exactly the machine of the person who opened the report.

That message lasts an instant, inside a themed menu, and is written for people
who already know what a shim is. The reader sees a broken ISO. Section 6 puts
an explanation in its place that says what to do. ⚠️ It does NOT make the image
boot with Secure Boot on: that would take a kernel signed with a key the
firmware accepts, which is a separate job.

These files belong to the penguins-eggs package: an update of it rewrites them.
That is why the fix lives in a script that gets rerun, as is already done for
branding.js and for the Calamares configuration.

  usage:  fix-eggs-menu-avvio.py [bc250|generic]

The edition is optional: without it only fixes 1-4 are applied and the menu
stays generic. build-iso.sh takes it from the .iso file name, which is the only
place where the edition is already written.
"""
import glob, io, os, re, sys

BASE = "/usr/lib/penguins-eggs/addons"
fatti = []

EDIZIONE = (sys.argv[1] if len(sys.argv) > 1 else "").strip().lower()

# For each edition: the tail of the menu entry, and the title at the top of the
# screen. Short on purpose: the text sits inside a fixed-width frame, and the
# previous one ("SkillFishOS - play and learn Linux", 34 characters) is the
# practical limit we know fits.
# ⚠️ ASCII hyphen, not a long dash: isolinux draws the same string too, and on
# BIOS boot it is not UTF-8.
EDIZIONI = {
    "bc250":   ("for AMD BC-250 boards only", "SkillFishOS - AMD BC-250 edition"),
    "generic": ("for standard PCs",           "SkillFishOS - Generic PC edition"),
}
if EDIZIONE and EDIZIONE not in EDIZIONI:
    sys.exit("edizione sconosciuta: %s (attese: %s)"
             % (EDIZIONE, ", ".join(sorted(EDIZIONI))))


def salva(p, t):
    if not os.path.exists(p + ".skfbak"):
        io.open(p + ".skfbak", "w", encoding="utf-8", newline="\n").write(
            io.open(p, encoding="utf-8", errors="replace").read())
    io.open(p, "w", encoding="utf-8", newline="\n").write(t)


# --- 1. the theme: title and labels ----------------------------------------
for p in glob.glob(BASE + "/*/theme/livecd/*grub.theme.cfg"):
    t = io.open(p, encoding="utf-8", errors="replace").read()
    o = t
    t = t.replace('title-text: "SkillFishOS - gioca e impara Linux"',
                  'title-text: "SkillFishOS - play and learn Linux"')
    t = t.replace('text = "Linea de Comando de GRUB"', 'text = "GRUB command line"')
    t = t.replace('text = "Linea de comando de GRUB"', 'text = "GRUB command line"')
    if t != o:
        salva(p, t)
        fatti.append("tema: " + os.path.basename(p))

for p in glob.glob(BASE + "/*/theme/livecd/*isolinux.theme.cfg"):
    t = io.open(p, encoding="utf-8", errors="replace").read()
    o = t
    t = t.replace("gioca e impara Linux", "play and learn Linux")
    if t != o:
        salva(p, t)
        fatti.append("tema: " + os.path.basename(p))


# --- 2. Safe Mode and Text Mode that actually do something --------------------
# Safe: no video mode setting by the kernel, no splash, messages visible.
#       It is the entry for "I see nothing".
# Text: stops at multi-user, without a graphical interface. It is the entry for
#       "the graphics crash" and for working from the command line.
SAFE = "nomodeset nosplash noquiet"
TEXT = "systemd.unit=multi-user.target nosplash noquiet"

for p in glob.glob(BASE + "/*/theme/livecd/*grub.main.cfg"):
    t = io.open(p, encoding="utf-8", errors="replace").read()
    o = t
    pezzi = t.split('menuentry "{{{fullname}}} ')
    for i, pz in enumerate(pezzi):
        if pz.startswith("Safe Mode"):
            pezzi[i] = pz.replace("{{{kernel_parameters}}} quiet splash loglevel=2",
                                  "{{{kernel_parameters}}} " + SAFE, 1)
        elif pz.startswith("Text Mode"):
            pezzi[i] = pz.replace("{{{kernel_parameters}}} quiet splash loglevel=2",
                                  "{{{kernel_parameters}}} " + TEXT, 1)
    t = 'menuentry "{{{fullname}}} '.join(pezzi)
    if t != o:
        salva(p, t)
        fatti.append("menu UEFI: " + os.path.basename(p))

for p in glob.glob(BASE + "/*/theme/livecd/*isolinux.main.cfg"):
    t = io.open(p, encoding="utf-8", errors="replace").read()
    o = t
    # ⚠️ isolinux did not even pass quiet splash: the same ISO booted in BIOS
    #    showed every kernel message, booted in UEFI showed the splash.
    t = t.replace("label Live\n  menu label {{{fullname}}} Live/Installation Mode  \n"
                  "  say \"Booting {{{fullname}}} GNU/Linux (kernel {{{kernel}}})\"\n"
                  "  linux {{{vmlinuz}}}\n"
                  "  append initrd={{{initrdImg}}} {{{kernel_parameters}}}",
                  "label Live\n  menu label {{{fullname}}} Live/Installation Mode  \n"
                  "  say \"Booting {{{fullname}}} GNU/Linux (kernel {{{kernel}}})\"\n"
                  "  linux {{{vmlinuz}}}\n"
                  "  append initrd={{{initrdImg}}} {{{kernel_parameters}}} quiet splash loglevel=2")
    t = t.replace("label Safe\n  menu label {{{fullname}}} Safe Mode\n"
                  "  say \"Booting {{{fullname}}} GNU/Linux (kernel {{{kernel}}})\"\n"
                  "  linux {{{vmlinuz}}} \n"
                  "  append initrd={{{initrdImg}}} {{{kernel_parameters}}} ",
                  "label Safe\n  menu label {{{fullname}}} Safe Mode\n"
                  "  say \"Booting {{{fullname}}} GNU/Linux in safe mode\"\n"
                  "  linux {{{vmlinuz}}} \n"
                  "  append initrd={{{initrdImg}}} {{{kernel_parameters}}} " + SAFE + " ")
    t = t.replace("label Text\n  menu label {{{fullname}}} Text Mode\n"
                  "  say \"Booting {{{fullname}}} GNU/Linux (kernel {{{kernel}}})\"\n"
                  "  linux {{{vmlinuz}}} \n"
                  "  append initrd={{{initrdImg}}} {{{kernel_parameters}}} ",
                  "label Text\n  menu label {{{fullname}}} Text Mode\n"
                  "  say \"Booting {{{fullname}}} GNU/Linux to a text console\"\n"
                  "  linux {{{vmlinuz}}} \n"
                  "  append initrd={{{initrdImg}}} {{{kernel_parameters}}} " + TEXT + " ")
    if t != o:
        salva(p, t)
        fatti.append("menu BIOS: " + os.path.basename(p))


# --- 3. the live system runs like the installed one ---------------------------
D = "/usr/lib/penguins-eggs/dist/classes/diversions.js"
t = io.open(D, encoding="utf-8", errors="replace").read()
VECCHIO = "kp += `boot=live components locales=${process.env.LANG} cow_spacesize=2G`;"
NUOVO = ("kp += `boot=live components locales=${process.env.LANG} cow_spacesize=2G "
         "mitigations=off split_lock_detect=off`;")
if VECCHIO in t:
    salva(D, t.replace(VECCHIO, NUOVO, 1))
    fatti.append("riga di avvio della live allineata al sistema installato")
elif NUOVO.split("cow_spacesize=2G ")[1][:14] in t:
    fatti.append("riga di avvio della live: gia' allineata")


# --- 4. btrfs compression on SSDs too --------------------------------------
for p in ("/etc/calamares/modules/fstab.conf",
          "/etc/penguins-eggs.d/distros/forky/calamares/modules/fstab.yaml"):
    if os.path.exists(p):
        t = io.open(p, encoding="utf-8").read()
        if "btrfs: discard,compress=lzo" in t:
            salva(p, t.replace("btrfs: discard,compress=lzo",
                               "btrfs: discard=async,compress=zstd:1"))
            fatti.append("fstab: sugli SSD btrfs usa zstd e discard asincrono")


# --- 5. the menu says which machine the image is for --------------------------
# Must come AFTER 2: that one matches the isolinux entries whole, label line
# included, and would not recognise them if already lengthened.
#
# ⚠️ The substitutions are written so they can run several times, and with
# DIFFERENT editions: the regular expression also eats a tail already added
# before putting one back. Without that, the second build of the day would have
# produced "Live/Installation for AMD BC-250 boards only for standard PCs" -
# or, worse, left the BC-250 text on the Generic because "there is already a
# tail, leave it alone". The two templates stay in the package from one build to
# the next, so this is not a theoretical case: it is the normal one.
if EDIZIONE:
    coda, titolo = EDIZIONI[EDIZIONE]

    # One log line per group, not per file: there are eight templates (four
    # names for two addon folders) and eight identical lines in the build log
    # say no more than one.
    def per_tutti(schema, regola, cosa):
        n_file = 0
        for p in glob.glob(BASE + schema):
            t = io.open(p, encoding="utf-8", errors="replace").read()
            n = regola(t)
            if n != t:
                salva(p, n)
                n_file += 1
        if n_file:
            fatti.append("%s (%d modelli)" % (cosa, n_file))

    # GRUB (UEFI boot): menuentry "{{{fullname}}} Live/Installation"
    R_GRUB = re.compile(r'(menuentry "\{\{\{fullname\}\}\} Live/Installation)'
                        r'(?: - [^"\n]*)?(")')
    per_tutti("/*/theme/livecd/*grub.main.cfg",
              lambda t: R_GRUB.sub(lambda m: m.group(1) + " - " + coda + m.group(2), t),
              "menu UEFI: dice «%s»" % coda)

    # isolinux (BIOS boot): menu label {{{fullname}}} Live/Installation Mode
    R_ISO = re.compile(r'(menu label \{\{\{fullname\}\}\} Live/Installation Mode)'
                       r'(?: - [^\n]*?)?(\s*\n)')
    per_tutti("/*/theme/livecd/*isolinux.main.cfg",
              lambda t: R_ISO.sub(lambda m: m.group(1) + " - " + coda + m.group(2), t),
              "menu BIOS: dice «%s»" % coda)

    # the title at the top of the screen: the largest text there is
    R_TIT = re.compile(r'title-text:\s*"[^"]*"')
    per_tutti("/*/theme/livecd/*grub.theme.cfg",
              lambda t: R_TIT.sub('title-text: "%s"' % titolo, t),
              "titolo: «%s»" % titolo)

# --- 6. if the kernel does not start, say why ---------------------------------
# Must come AFTER 2 and 5: those look for the «linux ...» lines and the titles
# in their original form, and here the lines change shape.
#
# Today, with Secure Boot on, GRUB prints «bad shim loader signature» and right
# after it «you need to load the kernel first», inside a themed menu, for an
# instant. The reader has no way to understand what happened or what to do.
#
# With this change the kernel load goes inside an `if`: if it fails, an
# explanation is printed and we wait for the user to read it.
#
# ⚠️ It does not say «Secure Boot» as if certain: `linux` can fail for other
# reasons too (damaged medium, missing file). It names the usual cause and
# leaves GRUB's message just above visible, which is the evidence.
MARCA = "if linux {{{vmlinuz}}}"

SPIEGA = [
    'echo ""',
    'echo "  This medium could not start its kernel."',
    'echo ""',
    'echo "  The usual cause is Secure Boot. SkillFishOS builds its own kernel,"',
    'echo "  and no firmware vendor has signed it, so a machine with Secure Boot"',
    'echo "  enabled refuses to start it. If the line above reads"',
    'echo "      Verification failed: Security Policy Violation"',
    'echo "  then that is what happened."',
    'echo ""',
    'echo "  Turn Secure Boot OFF in your BIOS/UEFI setup and start this medium"',
    'echo "  again. It has to stay off while you use SkillFishOS, because the"',
    'echo "  installed system runs the same kernel."',
    'echo ""',
    'echo "  Press a key to go back to the menu."',
    "sleep --interruptible 300",
]

# linux ... / initrd ... / {{{devicetree}}}, with the same indentation
R_AVVIO = re.compile(
    r'^(?P<i>[ \t]*)linux (?P<l>.*)\n'
    r'(?P=i)initrd (?P<r>.*)\n'
    r'(?P<dt>(?P=i)\{\{\{devicetree\}\}\}\n)?', re.M)


def avvolgi(t):
    def uno(m):
        i = m.group("i")
        dentro = i + "    "
        righe = ["%sif linux %s ; then" % (i, m.group("l")),
                 "%sinitrd %s" % (dentro, m.group("r"))]
        if m.group("dt"):
            righe.append(dentro + "{{{devicetree}}}")
        righe.append("%selse" % i)
        righe += [dentro + r for r in SPIEGA]
        righe.append("%sfi" % i)
        return "\n".join(righe) + "\n"
    return R_AVVIO.sub(uno, t)


n_file, gia = 0, 0
for p in glob.glob(BASE + "/*/theme/livecd/*grub.main.cfg"):
    t = io.open(p, encoding="utf-8", errors="replace").read()
    if MARCA in t:
        gia += 1
        continue
    n = avvolgi(t)
    if n != t:
        salva(p, n)
        n_file += 1
if n_file:
    fatti.append("menu UEFI: se il kernel non parte, dice che e' Secure Boot "
                 "(%d modelli)" % n_file)
elif gia:
    fatti.append("menu UEFI: la spiegazione su Secure Boot c'e' gia'")

if not fatti:
    print("   niente da fare, e' gia' tutto a posto")
for f in fatti:
    print("   " + f)


# --- controprova ------------------------------------------------------------
print("\n   controprova:")
brutte = 0
for p in glob.glob(BASE + "/*/theme/livecd/*.cfg"):
    t = io.open(p, encoding="utf-8", errors="replace").read()
    for frase in ("gioca e impara", "Linea de Comando"):
        if frase in t:
            print("      ANCORA: %s in %s" % (frase, os.path.basename(p)))
            brutte += 1
for p in glob.glob(BASE + "/*/theme/livecd/grub.main.cfg"):
    t = io.open(p, encoding="utf-8", errors="replace").read()
    # ⚠️ from section 6 on the line starts with «if linux »: looking only for
    # «linux » this check would find zero lines and always pass, that is, it
    # would stop checking without saying so.
    righe = [r.strip() for r in t.splitlines()
             if r.strip().startswith("linux ") or r.strip().startswith("if linux ")]
    if not righe:
        print("      ANCORA: in %s non trovo nessuna riga di avvio" % os.path.basename(p))
        brutte += 1
    elif len(set(righe)) < len(righe):
        print("      ANCORA: in %s ci sono voci di menu identiche" % os.path.basename(p))
        brutte += 1

# The Secure Boot explanation is there, and every entry that loads a kernel has
# it: a single uncovered entry is exactly the one the user picks first.
for p in glob.glob(BASE + "/*/theme/livecd/*grub.main.cfg"):
    t = io.open(p, encoding="utf-8", errors="replace").read()
    n_if = t.count("if linux {{{vmlinuz}}}")
    n_nudi = len([r for r in t.splitlines() if r.strip().startswith("linux {{{vmlinuz}}}")])
    if n_nudi:
        print("      ANCORA: %s ha %d voci senza la spiegazione su Secure Boot"
              % (os.path.basename(p), n_nudi))
        brutte += 1
    if n_if and "Security Policy Violation" not in t:
        print("      ANCORA: %s avvolge l'avvio ma non spiega niente"
              % os.path.basename(p))
        brutte += 1

# That the tail is there, that there is ONLY ONE, and that it is THIS edition's:
# the wrong tail is worse than none, because it sends the right person away,
# convinced they have the wrong image.
if EDIZIONE:
    coda, titolo = EDIZIONI[EDIZIONE]
    altre = [c for e, (c, _) in EDIZIONI.items() if e != EDIZIONE]
    for p in (glob.glob(BASE + "/*/theme/livecd/*grub.main.cfg")
              + glob.glob(BASE + "/*/theme/livecd/*isolinux.main.cfg")):
        t = io.open(p, encoding="utf-8", errors="replace").read()
        if t.count(coda) != 1:
            print("      ANCORA: %s nomina l'edizione %d volte invece di 1"
                  % (os.path.basename(p), t.count(coda)))
            brutte += 1
        for a in altre:
            if a in t:
                print("      ANCORA: %s porta la scritta dell'altra edizione (%s)"
                      % (os.path.basename(p), a))
                brutte += 1
    print("      la voce di avvio dice: Live/Installation - %s" % coda)
else:
    print("      nessuna edizione indicata: il menu resta generico")
print("      testo in altre lingue o voci doppie rimaste: %d" % brutte)
sys.exit(1 if brutte else 0)
