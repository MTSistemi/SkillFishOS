#!/usr/bin/env python3
# Makes booting after a Calamares installation reliable.
#
# TWO SEPARATE PROBLEMS, not just one (verified in a VM on 10/08/2026)
# =====================================================================
#
# A) #12 - btrfs: GRUB cannot read the kernel
# ---------------------------------------------------
# Symptom: the GRUB menu appears, then "fine prematura del file
# /@/boot/vmlinuz-...". So it is NOT a badly installed bootloader: GRUB found
# grub.cfg and resolved the subvolume correctly.
#
# Measured cause: the kernel files written by `unpackfs` have an extent map that
# does NOT cover the declared size. The last 512 bytes are missing, and filefrag
# shows the last extent without the `eof` flag. GRUB reads the extent tree and
# stops there: it is right to complain, the file on disk really is incomplete.
# The Linux kernel reads it anyway, so the problem only shows at boot.
#
# Proof in the same installation: the kernel copied with `cp` by the boot_deploy
# module is healthy (`last,eof`), those out of unpackfs are not.
# On a healthy system every way of writing (cp, dd, cat, unsquashfs) with any
# mount option (defaults, zstd, zlib) produces correct files.
#
# Fix: rewrite kernel and initrd after installation, with --reflink=never
# (without it btrfs reuses the same broken extents and repairs nothing - a
# mistake I fell into on the first attempt). So /boot stays INSIDE btrfs:
# snapshots still include it and rollback stays possible, which was the
# requirement.
#
# The work is done by /usr/local/bin/skillfish-fix-boot-extents, shipped by
# skillfish-base. The shell loop CANNOT go straight into the YAML: Calamares'
# shellprocess module expands $... as its own variables and the installation
# dies with "variabili mancanti: f,f,f,f,f".
#
# B) #20 - the removable EFI fallback is incomplete
# --------------------------------------------------
# The BC-250 firmware very often boots from the *removable* EFI path
# \EFI\BOOT\BOOTX64.EFI instead of the distribution's NVRAM entry.
# With `installEFIFallback: true` Calamares copies shim + grubx64 there, but NOT
# the `grub.cfg` stub that sits next to the binary in the distribution's
# directory. The GRUB booted from there therefore has a prefix that resolves no
# configuration and drops to `grub rescue>`.
#
# Typing `exit` hands control back to the firmware, which tries the next entry
# (the good one) and the system boots: exactly the symptom described in #20. The
# cause has nothing to do with the filesystem, which is why it hits both btrfs
# and ext4.
#
# THE FIX
# -------------
# After the `bootloader` module, in the chroot of the freshly installed system,
# we run grub-install again twice: once for the normal NVRAM entry and once with
# `--removable`, which writes a **standalone** BOOTX64.EFI (correct prefix and
# config stub in the right place). Then a final update-grub.
#
# On btrfs grub-install runs with the real mount layout, so grub-probe works out
# by itself the prefix including the subvolume (/@/boot/grub).
#
# Note on Secure Boot: `--removable` writes grub directly, not shim. On the
# BC-250 Secure Boot is not enabled. If one day it were, the signed NVRAM entry
# is still installed by the first grub-install: the fallback replaces nothing,
# it adds.
#
# Run AFTER eggs has generated /etc/calamares and BEFORE producing the ISO.
import os
import subprocess
import re
import shutil

# WARNING: `eggs produce` REGENERATES /etc/calamares from its own templates and
# throws away any change made by hand to the generated file. Verified on
# 10/08/2026 by inspecting the produced ISO: it held the eggs version.
# So the fix must be written into the TEMPLATE, which is what really ends up in
# the image. We update the generated file anyway, so the live configuration and
# the ISO's stay consistent.
MODDIR = "/etc/calamares/modules"

# The RIGHT template is not the one in /usr/lib (which is only the package's
# reference copy). eggs reads from:
#     /etc/penguins-eggs.d/distros/<distroUniqueId>/calamares/modules
# as seen in dist/classes/incubation/installer.js. On our image distroUniqueId is
# "forky". Find it with a glob instead of hardcoding it: it will change when the
# Debian base changes.
import glob as _glob
_c = _glob.glob("/etc/penguins-eggs.d/distros/*/calamares/modules")
TPLDIRS = _c if _c else []

# --- 1. the post-bootloader step ------------------------------------------
RECONF = os.path.join(MODDIR, "shellprocess@boot_reconfigure.conf")
RECONF_BODY = """---
message: Final reconfiguration of the kernel and bootloader...
dontChroot: false
timeout: 900
script:
    - chmod 644 /boot/vmlinuz-`uname -r`
    - chown 0:0 /boot/vmlinuz-`uname -r`
    - INITRD=No dpkg-reconfigure -fnoninteractive linux-image-`uname -r` || true
    - test -s /boot/initrd.img-`uname -r` || update-initramfs -c -k `uname -r`
    - /usr/local/bin/skillfish-fix-boot-extents
    - >-
      grub-install --target=x86_64-efi --efi-directory=/boot/efi
      --bootloader-id=skillfishos --recheck || true
    - >-
      grub-install --target=x86_64-efi --efi-directory=/boot/efi
      --removable --recheck || true
    - /usr/local/bin/skillfish-grub-btrfs riaccendi || true
    # update-grub below regenerates the menu WITH the snapshots: what is suspended
    # before the bootloader is resumed right away.
    - update-grub || true
"""

# --- 1c. what must be done AFTER the live user is gone ----------------------
# ⚠️ THESE TWO LINES WERE IN boot_reconfigure AND DID THE OPPOSITE OF THE
# DAMAGE THEY WERE MEANT TO PREVENT.
#
# In the eggs sequence the live user is deleted by the removeuser module, which
# runs AFTER boot_reconfigure. So when boot_reconfigure runs our scripts,
# /etc/passwd STILL HAS TWO users: "live" (uid 1000, the image's one) and the one
# the installer has just created (uid 1001). Hence two faults, seen on complete
# installs in a VM on 19/08/2026:
#
#   - skillfish-clean-live-autologin found "live" still existing and left the
#     autologin alone. Right after, removeuser deleted the user: the installed
#     system was left with autologin.conf naming someone who no longer exists.
#   - skillfish-games-subvolume gave /games to the FIRST user with uid >= 1000,
#     that is to "live". With that one deleted, /games belonged to an orphan uid
#     and the real user could not write to it: the games subvolume, useless to
#     the very person who has to use it.
#
# Moving the lines further down inside boot_reconfigure was not enough: the whole
# module runs too early. It needs a step of its own, hooked after removeuser -
# which is why below we touch the sequence too.
PULIZIA_NOME = "shellprocess@post_removeuser"
PULIZIA_ID = "post_removeuser"
PULIZIA = os.path.join(MODDIR, PULIZIA_NOME + ".conf")
PULIZIA_BODY = """---
message: Finishing up the new system...
dontChroot: false
timeout: 300
script:
    - /usr/local/bin/skillfish-clean-live-autologin || true
    # /games is a subvolume of its own: here copy-on-write is turned off while it
    # is still EMPTY (afterwards the flag would convert nothing) and it is given
    # to the user created by the installer, now the only one left.
    - /usr/local/bin/skillfish-games-subvolume prepara || true
"""

# --- 1b. default partitioning: btrfs with a swap file ---------------------
# The eggs template proposes ext4 and no swap. We want btrfs (needed for
# snapshots and rollback, part of the system's identity) and swap on a FILE
# instead of a partition: on btrfs it is resized without repartitioning, and it
# does not clutter the partition table.
PART_SUBS = [
    ('defaultFileSystemType:  "ext4"', 'defaultFileSystemType:  "btrfs"'),
    ("defaultFileSystemType: \"ext4\"", 'defaultFileSystemType:  "btrfs"'),
    ("initialSwapChoice: none", "initialSwapChoice: file"),
]


def btrfs_first(text):
    """Put btrfs at the top of availableFileSystemTypes.

    defaultFileSystemType is not enough. Checked by booting the ISO in a VM: the
    filesystem drop-down showed **ext4** while the partition preview below said
    Btrfs, because the two read different things. The preview uses
    defaultFileSystemType, the drop-down preselects the FIRST element of
    availableFileSystemTypes, which was ext4.

    A user who does not look at the preview installs ext4 believing they took what
    we suggest, and loses snapshots and rollback, half of the reason why we use
    btrfs. With btrfs at the top of the list, drop-down and preview say the same
    thing whichever of the two wins.
    """
    m = re.search(r"^availableFileSystemTypes:\s*\n((?:\s*-\s*\S+\s*\n)+)", text, re.M)
    if not m:
        return text, None
    items = re.findall(r"-\s*(\S+)", m.group(1))
    if not items or items[0] == "btrfs" or "btrfs" not in items:
        return text, items
    ordered = ["btrfs"] + [i for i in items if i != "btrfs"]
    indent = re.match(r"(\s*)-", m.group(1)).group(1)
    block = "".join("%s- %s\n" % (indent, i) for i in ordered)
    return text[:m.start(1)] + block + text[m.end(1):], ordered


# --- 1c. the filesystem menu must offer the default first -------------------
# Verified by booting the ISO: the menu showed ext4 while the partition preview
# below said Btrfs. They read different things — the preview uses
# defaultFileSystemType, the menu preselects the FIRST of availableFileSystemTypes.
#
# And the list does not come from the template: eggs builds it at every produce,
# in customize-partitions.js, starting from ['ext4'] and adding the others. It
# also decides defaultFileSystemType, by reading `df -T /`, that is the
# filesystem of the build machine. Fixing the template was useless: it gets
# overwritten.
#
# The patch does not force btrfs: it moves to the top WHATEVER eggs chose as
# default, so menu and preview always agree. If one day we built on an ext4
# machine, the menu would propose ext4 — consistent.
#
# WARNING: this is a file of the penguins-eggs package. An eggs update overwrites
# it, as with branding.js. Run this again after every apt upgrade.
CUSTPART = "/usr/lib/penguins-eggs/dist/classes/incubation/customize/customize-partitions.js"
CUSTPART_MARK = "SkillFishOS: il predefinito per primo"
CUSTPART_PATCH = """    // %s
    if (partition.availableFileSystemTypes.includes(partition.defaultFileSystemType)) {
        partition.availableFileSystemTypes = [partition.defaultFileSystemType].concat(
            partition.availableFileSystemTypes.filter(function (f) { return f !== partition.defaultFileSystemType; }));
    }
""" % CUSTPART_MARK


def patch_eggs_fslist():
    if not os.path.exists(CUSTPART):
        print("ATTENZIONE: manca", CUSTPART)
        return False
    with open(CUSTPART, encoding="utf-8") as f:
        t = f.read()
    if CUSTPART_MARK in t:
        print("OK  : customize-partitions.js gia' corretto")
        return True
    anchor = "    fs.writeFileSync(filePartition, yaml.dump(partition), 'utf-8');"
    if anchor not in t:
        print("KO  : customize-partitions.js non ha la forma attesa, non lo tocco")
        return False
    backup(CUSTPART)
    with open(CUSTPART, "w", encoding="utf-8") as f:
        f.write(t.replace(anchor, CUSTPART_PATCH + anchor, 1))
    print("OK  : customize-partitions.js -> il predefinito va in cima al menu")
    return True



# --- 1d. the slideshow during installation, in four languages ---------------
# The texts were hardcoded in Italian: whoever installed in Polish watched five
# screens in a language they may not know, just as the system introduces itself.
# They are not images with text in them (there is a single background), so
# translating was enough: the QML now reads Qt.locale(), which Calamares sets
# when the user picks the language on the first page.
#
# HERE WAS THE MISTAKE, and it cost two ISOs to redo.
#
# I copied the slideshow only into /etc/calamares/branding/*/show.qml. That is the
# GENERATED folder: eggs rewrites it from scratch at every `produce`, taking the
# file from its own addons. As a result the image got its Italian version of 4127
# bytes instead of our multilingual one of 9617 — and a Polish install showed the
# interface in Polish and the slides in Italian.
#
# We were fixing the RESULT instead of the SOURCE. Now both are written:
#   /usr/lib/penguins-eggs/addons/*/theme/calamares/branding/show.qml   <- source
#   /etc/calamares/branding/*/show.qml                                  <- generated
# The second is only there so the installer starts out correct without
# regenerating; the first is what ends up in the ISO.
SLIDESHOW_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "..", "theme", "calamares", "show.qml")
SLIDESHOW_ADDONS = "/usr/lib/penguins-eggs/addons/*/theme/calamares/branding/show.qml"


def install_slideshow():
    src = os.path.normpath(SLIDESHOW_SRC)
    if not os.path.exists(src):
        print("ATTENZIONE: manca", src)
        return False

    sorgenti = 0
    for dst in _glob.glob(SLIDESHOW_ADDONS):
        backup(dst)
        shutil.copy(src, dst)
        sorgenti += 1

    generati = 0
    for d in _glob.glob("/etc/calamares/branding/*"):
        if not os.path.isdir(d):
            continue
        dst = os.path.join(d, "show.qml")
        backup(dst)
        shutil.copy(src, dst)
        generati += 1

    print("OK  : presentazione multilingua in %d sorgenti di eggs e %d branding generati"
          % (sorgenti, generati))
    if sorgenti == 0:
        print("ATTENZIONE: nessun addon di eggs trovato in %s" % SLIDESHOW_ADDONS)
        print("            senza quello, la produce la sovrascrivera' di nuovo")
    return sorgenti > 0


# --- 2. subvolume layout that is safe for GRUB ----------------------------
# No @boot: /boot stays inside @, so GRUB does not have to cross a second
# subvolume to find its own configuration (it was the "@boot subvolume not
# found" error of #12).
#
# /@games is the games subvolume: no copy-on-write and, given how btrfs
# snapshots work, automatically left out of the snapshots of @.
#
# ⚠️ THIS BLOCK USED TO BE ONLY PRINTED. There was a check saying
# "OK: mount.conf ha gia' il layout con /@" and, otherwise, suggesting this text
# to the operator. Nobody ever wrote it. So adding /@games to it had no effect:
# the ISO of 19/08/2026 came out without the games subvolume although everything
# else - the tool, the call in the installer - was there. Now the block is
# APPLIED, to the eggs template and to the live configuration.
WANT_SUBVOLS = """btrfsSubvolumes:
    - mountPoint: /
      subvolume: /@
    - mountPoint: /home
      subvolume: /@home
    - mountPoint: /var/cache
      subvolume: /@cache
    - mountPoint: /var/log
      subvolume: /@log
    - mountPoint: /games
      subvolume: /@games
"""


def scrivi_sottovolumi(percorso):
    """Replace the list of subvolumes in a mount.yaml/mount.conf.

    Everything from 'btrfsSubvolumes:' to the next top-level key (btrfsSwapSubvol)
    is replaced, comments included: the eggs template has some in between, and
    leaving them mixed with our lines would make the file unreadable.
    """
    if not os.path.exists(percorso):
        return False
    with open(percorso, encoding="utf-8") as f:
        t = f.read()
    i = t.find("btrfsSubvolumes:")
    if i == -1:
        print("ATTENZIONE: %s non ha btrfsSubvolumes, non lo tocco" % percorso)
        return False
    m = re.search(r"^btrfsSwapSubvol:", t[i:], re.M)
    if not m:
        print("ATTENZIONE: %s non ha btrfsSwapSubvol, non so dove finisce l'elenco"
              % percorso)
        return False
    nuovo = t[:i] + WANT_SUBVOLS + "\n" + t[i + m.start():]
    if nuovo == t:
        print("      gia' a posto:", percorso)
        return True
    backup(percorso)
    with open(percorso, "w", encoding="utf-8", newline="\n") as f:
        f.write(nuovo)
    print("OK  : sottovolumi (con /@games) scritti in", percorso)
    return True


def backup(path):
    if os.path.exists(path) and not os.path.exists(path + ".skfbak"):
        shutil.copy(path, path + ".skfbak")


def dichiara_istanza(testo):
    """Add the instance of our shellprocess to the 'instances:' list.

    ⚠️ WITHOUT THIS THE STEP LOADS AND RUNS NOTHING. With the module@instance syntax
    Calamares does not look the file up by name: it wants an entry in 'instances:'
    saying which configuration to use. Without it the module starts anyway and only
    leaves in the log

        WARNING: No script given for ShellProcessJob "shellprocess@..."
        WARNING: No commands to execute "shellprocess@..."

    The installation succeeds, the step counts as run, and it did nothing: this is
    how an image went out with the live autologin still inside (19/08/2026), even
    though the sequence was right.
    """
    if PULIZIA_ID in testo and "module: shellprocess" in testo:
        return testo, False
    m = re.search(r"^(\s*)- id: \w+\n(\s*)module: shellprocess\n(\s*)config: \S+\n",
                  testo, re.M)
    if not m:
        return testo, False
    sp = m.group(1)
    voce = ("%s- id: %s\n%smodule: shellprocess\n%sconfig: %s.conf\n"
            % (sp, PULIZIA_ID, m.group(2), m.group(3), PULIZIA_NOME))
    return testo[:m.end()] + voce + testo[m.end():], True


def aggancia_pulizia(percorso):
    """Put the post_removeuser step in the sequence AND among the instances.

    It serves both the settings.yaml TEMPLATE (from which eggs regenerates
    everything at each produce) and the live settings.conf. If only the latter is
    touched, the fix does not get into the ISO.
    """
    if not os.path.exists(percorso):
        return False
    with open(percorso, encoding="utf-8") as f:
        s = f.read()
    orig = s
    # The step used to be called pulizia_live. If the old name is left in the
    # sequence, Calamares loads it, finds no instance and carries on: a ghost step
    # that does nothing and looks executed in the log.
    for vecchio in ("shellprocess@pulizia_live",):
        s = "\n".join(r for r in s.split("\n") if vecchio not in r)
        if s != orig:
            print("      tolto dalla sequenza il vecchio %s" % vecchio)
    s, aggiunta = dichiara_istanza(s)
    if aggiunta:
        print("OK  : istanza %s dichiarata in %s" % (PULIZIA_ID, percorso))

    if PULIZIA_NOME not in s.split("sequence:")[-1]:
        messo = False
        for riga in ("      - removeuser\n", "    - removeuser\n"):
            if riga in s:
                sp = riga[:len(riga) - len(riga.lstrip())]
                s = s.replace(riga, riga + sp + "- " + PULIZIA_NOME + "\n", 1)
                print("OK  : %s agganciato dopo removeuser in %s"
                      % (PULIZIA_NOME, percorso))
                messo = True
                break
        if not messo:
            print("ATTENZIONE: in %s non c'e' removeuser: il passo non e' agganciato"
                  % percorso)
    if s == orig:
        print("      gia' a posto:", percorso)
        return True
    backup(percorso)
    with open(percorso, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
    return True


def main():
    patch_eggs_fslist()
    install_slideshow()
    if not os.path.isdir(MODDIR):
        raise SystemExit("FATAL: %s non esiste — eggs ha gia' generato la config?" % MODDIR)

    # 1) the eggs templates: these are what ends up in the ISO
    if not TPLDIRS:
        print("ATTENZIONE: nessun template sotto /etc/penguins-eggs.d/distros/*/calamares/modules")
        print("            senza il template la correzione NON entrera' nella ISO")
    for d in TPLDIRS:
        tpl = os.path.join(d, "shellprocess@boot_reconfigure.yaml")
        backup(tpl)
        with open(tpl, "w", encoding="utf-8") as f:
            f.write(RECONF_BODY)
        print("OK  : scritto il TEMPLATE", tpl)

    # 2) and the live configuration, for consistency
    backup(RECONF)
    with open(RECONF, "w", encoding="utf-8") as f:
        f.write(RECONF_BODY)
    print("OK  : scritto", RECONF)

    # 2b) the autologin cleanup step: template + live config
    #     + the hook in the sequence, in the two places that matter.
    for d in TPLDIRS + [MODDIR]:
        for vecchio in ("shellprocess@pulizia_live.yaml", "shellprocess@pulizia_live.conf"):
            v = os.path.join(d, vecchio)
            if os.path.exists(v):
                os.remove(v)
                print("      rimosso il file del vecchio passo", v)
    for d in TPLDIRS:
        tpl = os.path.join(d, PULIZIA_NOME + ".yaml")
        with open(tpl, "w", encoding="utf-8", newline="\n") as f:
            f.write(PULIZIA_BODY)
        print("OK  : scritto il TEMPLATE", tpl)
    with open(PULIZIA, "w", encoding="utf-8", newline="\n") as f:
        f.write(PULIZIA_BODY)
    print("OK  : scritto", PULIZIA)
    for d in TPLDIRS:
        aggancia_pulizia(os.path.join(os.path.dirname(d), "settings.yaml"))
    aggancia_pulizia("/etc/calamares/settings.conf")

    # partitioning: both in the template and in the live config
    for d in TPLDIRS + [MODDIR]:
        for name in ("partition.yaml", "partition.conf"):
            f = os.path.join(d, name)
            if not os.path.exists(f):
                continue
            with open(f, encoding="utf-8") as fh:
                t = fh.read()
            orig = t
            for a, b in PART_SUBS:
                if a in t:
                    t = t.replace(a, b)
            t, fslist = btrfs_first(t)
            if fslist:
                print("      elenco filesystem:", " ".join(fslist))
            if t != orig:
                backup(f)
                with open(f, "w", encoding="utf-8") as fh:
                    fh.write(t)
                print("OK  : partizionamento corretto in", f)
            fs = "btrfs" if 'defaultFileSystemType:  "btrfs"' in t or "defaultFileSystemType: btrfs" in t else "?"
            sw = "file" if "initialSwapChoice: file" in t else "?"
            print("      %s -> filesystem=%s swap=%s" % (name, fs, sw))

    # The subvolumes: in the template (which goes into the ISO) and in the live config.
    for d in TPLDIRS:
        scrivi_sottovolumi(os.path.join(d, "mount.yaml"))
    mount = os.path.join(MODDIR, "mount.conf")
    scrivi_sottovolumi(mount)
    if os.path.exists(mount):
        with open(mount, encoding="utf-8") as f:
            s = f.read()
        if "/@boot" in s:
            print("ATTENZIONE: mount.conf contiene un sottovolume @boot — GRUB non lo trovera'")
    else:
        print("ATTENZIONE: manca", mount)

    boot = os.path.join(MODDIR, "bootloader.conf")
    if os.path.exists(boot):
        with open(boot, encoding="utf-8") as f:
            s = f.read()
        print("info: installEFIFallback =",
              "true" if "installEFIFallback: true" in s else "NON impostato a true")

    seq = "/etc/calamares/settings.conf"
    if os.path.exists(seq):
        with open(seq, encoding="utf-8") as f:
            s = f.read()
        i_boot = s.find("- bootloader\n")
        i_reco = s.find("- shellprocess@boot_reconfigure")
        if i_boot == -1 or i_reco == -1:
            print("ATTENZIONE: non trovo i due moduli nella sequenza di settings.conf")
        elif i_reco < i_boot:
            print("ATTENZIONE: boot_reconfigure viene PRIMA di bootloader: il fix non avrebbe effetto")
        else:
            print("OK  : boot_reconfigure viene dopo bootloader nella sequenza")

        i_rem = s.find("- removeuser")
        i_pul = s.find("- " + PULIZIA_NOME)
        if i_pul == -1:
            print("ATTENZIONE: manca %s: l'accesso automatico della live"
                  " resterebbe nel sistema installato" % PULIZIA_NOME)
        elif i_rem != -1 and i_pul < i_rem:
            print("ATTENZIONE: la pulizia viene PRIMA di removeuser: non avrebbe effetto")
        else:
            print("OK  : la pulizia dell'accesso automatico viene dopo removeuser")


def sospendi_snapshot():
    """Suspend the snapshot detector of grub-btrfs during the installation.

    THE PROBLEM (Cyryl Sochacki, reproduced on 19/08/2026)
    The Calamares `bootloader` module runs grub-mkconfig, which runs
    /etc/grub.d/41_snapshots-btrfs. If the target disk ALREADY has snapshots, as
    when reinstalling over a SkillFishOS, that hook tries to mount them by UUID;
    inside the chroot /dev/disk/by-uuid is not populated, the mount fails and its 32
    travels up until the whole installation fails:

        Detecting snapshots ...
        mount: /tmp/grub-btrfs.XXXX: special device
               /dev/disk/by-uuid/<uuid> does not exist.

    On an erased disk it does not show: there are no snapshots and the hook has
    nothing to mount. That is why our tests had always missed it.

    The line is added to shellprocess@boot_deploy, the only step that runs BEFORE
    the bootloader and is outside the chroot (so it has ${ROOT}). eggs writes that
    module: it is adjusted here, with everything else that eggs regenerates.
    boot_reconfigure switches it back on, calling update-grub right after.
    """
    f = os.path.join(MODDIR, "shellprocess@boot_deploy.conf")
    if not os.path.exists(f):
        print("ATTENZIONE: manca shellprocess@boot_deploy.conf, non sospendo grub-btrfs")
        return
    with open(f, encoding="utf-8") as fh:
        s = fh.read()
    if "skillfish-grub-btrfs" in s:
        print("OK  : grub-btrfs gia' sospeso in boot_deploy")
        return
    s = s.rstrip("\n") + (
        "\n    # Sospende il rilevatore di snapshot PRIMA di grub-mkconfig: con snapshot\n"
        "    # gia' sul bersaglio fallisce con 32 dentro il chroot. Lo riaccende\n"
        "    # shellprocess@boot_reconfigure.\n"
        "    - >-\n"
        "      ${ROOT}/usr/local/bin/skillfish-grub-btrfs spegni ${ROOT} || true\n")
    with open(f, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(s)
    print("OK  : grub-btrfs sospeso durante l'installazione (boot_deploy)")

    # ⚠️ AND THAT IS NOT ENOUGH. Verified by opening the ISO of 19/08/2026: eggs
    # REGENERATES shellprocess@boot_deploy.conf while producing - in the image the
    # file has its header "on Skillfishos, penguins-eggs 26.5.12" and our line is
    # gone. The build log said "sospeso" and that was true on the board, but not
    # in the image: a fix visible in the logs and not in the product.
    #
    # So the detector is suspended HERE, on the producing machine: that file
    # (/etc/default/grub-btrfs/config) is cloned into the image as is, and nobody
    # regenerates it. On the target boot_reconfigure turns it back on, being a
    # file of ours that survives. On the board build-iso.sh turns it back on at
    # the end of the production.
    sgb = "/usr/local/bin/skillfish-grub-btrfs"
    if os.path.exists(sgb):
        subprocess.run([sgb, "spegni"], check=False)
        print("OK  : rilevatore sospeso anche sulla macchina che produce")
    else:
        print("ATTENZIONE: manca %s, l'immagine partira' col rilevatore acceso" % sgb)


def verify():
    """Check that the fix is where it is needed. Trust is not enough: the first
    time eggs had overwritten everything and I only noticed on opening the ISO."""
    ok = True
    for d in TPLDIRS + [MODDIR]:
        for name in ("partition.yaml", "partition.conf"):
            f = os.path.join(d, name)
            if not os.path.exists(f):
                continue
            with open(f, encoding="utf-8") as fh:
                t = fh.read()
            bad = []
            if '"ext4"' in t and 'defaultFileSystemType:  "ext4"' in t:
                bad.append("filesystem ancora ext4")
            if "initialSwapChoice: none" in t:
                bad.append("swap ancora none")
            fs = re.search(r"^availableFileSystemTypes:\s*\n\s*-\s*(\S+)", t, re.M)
            if fs and fs.group(1) != "btrfs":
                bad.append("nel menu comparirebbe %s per primo" % fs.group(1))
            print(("KO  : %s -> %s" % (f, ", ".join(bad))) if bad
                  else "OK  : %s -> btrfs + swap su file" % f)
            if bad:
                ok = False

    if os.path.exists(CUSTPART):
        with open(CUSTPART, encoding="utf-8") as f:
            if CUSTPART_MARK in f.read():
                print("OK  : eggs mettera' il filesystem predefinito in cima al menu")
            else:
                print("KO  : customize-partitions.js NON corretto: il menu proporra' ext4")
                ok = False

    # ⚠️ HAVING THE FOUR LANGUAGES IS NOT ENOUGH: they must be written properly.
    # The slideshow shipped in Polish with NO diacritics at all - "Juz prawie",
    # "Twoj", "za chwile", "gre" instead of "Już prawie", "Twój", "za chwilę",
    # "grę" - for five whole slides. Seen on video in a VM on 20/08/2026. The
    # Polish of the apps and the site is correct (Cyryl wrote it); this text I
    # had written, and I had written it mangled.
    # The very audience that devoted a video chapter titled "wloski to nie
    # polski" to us is the one that notices first.
    diacritici = u"ąćęłńóśźżĄĆĘŁŃÓŚŹŻ"
    for d in _glob.glob("/etc/calamares/branding/*/show.qml"):
        with open(d, encoding="utf-8") as f:
            t = f.read()
        manca = []
        if not ('"pl":' in t and '"uk":' in t and "Qt.locale()" in t):
            manca.append("non e' in quattro lingue")
        if not any(c in t for c in diacritici):
            manca.append("il polacco non ha un solo segno diacritico")
        if not re.search(u"[Ѐ-ӿ]", t):
            manca.append("l'ucraino non ha caratteri cirillici")
        if manca:
            print("KO  : %s -> %s" % (d, "; ".join(manca)))
            ok = False
        else:
            print("OK  : %s -> presentazione in quattro lingue, scritte per bene" % d)

    targets = [(os.path.join(d, "shellprocess@boot_reconfigure.yaml"), "template eggs")
               for d in TPLDIRS] + [(RECONF, "config viva")]
    for path, what in targets:
        if not os.path.exists(path):
            print("KO  : manca %s (%s)" % (path, what)); ok = False; continue
        with open(path, encoding="utf-8") as f:
            t = f.read()
        # ⚠️ It used to look for three strings that were there anyway, so the
        #    check passed even when the fix that matters was missing.
        #    A check that cannot fail is not a check.
        miss = [k for k in ("skillfish-fix-boot-extents", "--removable", "update-grub",
                            "dpkg-reconfigure -fnoninteractive linux-image-`uname -r` || true",
                            "update-initramfs -c -k",
                               "skillfish-grub-btrfs riaccendi") if k not in t]
        if miss:
            print("KO  : %s (%s) senza: %s" % (path, what, ", ".join(miss))); ok = False
        else:
            print("OK  : %s (%s) contiene tutte le correzioni" % (path, what))

    # The subvolumes, template included. ⚠️ This check was missing, and it is why
    # an ISO shipped without /@games while the rest of the chain was there: what
    # the script knows does not count, what ends up in the file does.
    for path, what in ([(os.path.join(d, "mount.yaml"), "template eggs")
                        for d in TPLDIRS] + [(os.path.join(MODDIR, "mount.conf"),
                                              "config viva")]):
        if not os.path.exists(path):
            print("KO  : manca %s (%s)" % (path, what)); ok = False; continue
        with open(path, encoding="utf-8") as f:
            t = f.read()
        if "subvolume: /@games" not in t:
            print("KO  : %s (%s) senza /@games: i giochi finirebbero dentro @"
                  % (path, what)); ok = False
        elif "/@boot" in t:
            print("KO  : %s (%s) ha un sottovolume @boot" % (path, what)); ok = False
        else:
            print("OK  : %s (%s) -> sottovolumi con /@games" % (path, what))

    # The step that runs after removeuser. THREE things are needed together, and
    # one out of place is enough for nothing to happen without anyone noticing:
    #   1) the file with the commands
    #   2) the entry in the sequence, after removeuser
    #   3) the instance declaration - without it, Calamares loads the module and
    #      leaves only a WARNING in the log
    for d in TPLDIRS:
        path = os.path.join(d, PULIZIA_NOME + ".yaml")
        if not os.path.exists(path):
            print("KO  : manca %s (template del passo)" % path); ok = False
        else:
            with open(path, encoding="utf-8") as f:
                t = f.read()
            manca = [k for k in ("skillfish-clean-live-autologin",
                                 "skillfish-games-subvolume prepara") if k not in t]
            if manca:
                print("KO  : %s senza: %s" % (path, ", ".join(manca))); ok = False
            else:
                print("OK  : %s (template del passo)" % path)

        seq = os.path.join(os.path.dirname(d), "settings.yaml")
        if not os.path.exists(seq):
            print("KO  : manca %s" % seq); ok = False; continue
        with open(seq, encoding="utf-8") as f:
            t = f.read()
        if ("id: " + PULIZIA_ID) not in t:
            print("KO  : %s non dichiara l'istanza %s: il passo non eseguirebbe"
                  " niente" % (seq, PULIZIA_ID)); ok = False
        elif PULIZIA_NOME not in t.split("sequence:")[-1]:
            print("KO  : %s non ha %s nella sequenza" % (seq, PULIZIA_NOME)); ok = False
        elif t.rfind(PULIZIA_NOME) < t.find("- removeuser"):
            print("KO  : %s: il passo viene prima di removeuser" % seq); ok = False
        else:
            print("OK  : %s -> istanza dichiarata e passo dopo removeuser" % seq)
    return ok


if __name__ == "__main__":
    main()
    # Suspends the grub-btrfs snapshot detector during installation:
    # without this, reinstalling over a system that already has snapshots makes
    # grub-mkconfig die with 32 inside the chroot, taking the whole install down.
    sospendi_snapshot()
    print()
    raise SystemExit(0 if verify() else 1)
