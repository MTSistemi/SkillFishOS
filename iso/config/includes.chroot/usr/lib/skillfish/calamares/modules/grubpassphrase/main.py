"""An encrypted disk that opens at the first question, with any keyboard.

skillfish-grub-passphrase does the work and says why; here it gets the passphrase, which
only the installer knows. It runs right after the disk is mounted and before the system is
copied: a passphrase GRUB would not take stops the installation now, with the reason,
instead of leaving a computer that does not start.
"""
import os
import subprocess

import libcalamares

TOOL = "/usr/local/bin/skillfish-grub-passphrase"


def pretty_name():
    return "Preparing the passphrase of the disk."


def encrypted_root(partitions):
    """The partition GRUB has to open by itself, or None: with a /boot in the clear it
    opens nothing."""
    root = None
    for p in partitions or []:
        if p.get("mountPoint") == "/boot" and not p.get("luksMapperName"):
            return None
        if p.get("mountPoint") == "/" and p.get("luksMapperName") and p.get("luksPassphrase"):
            root = p
    return root


def stopped(said, lang):
    """The installation ends here, before anything was copied."""
    if (lang or "").startswith("it"):
        return ("GRUB", (said + "\n\n" if said else "") +
                "GRUB non potrebbe aprire il disco con questa password. Ricomincia e scegline una di "
                "sole lettere e numeri che stanno allo stesso posto sulla tastiera americana, oppure "
                "la tastiera americana.")
    return ("GRUB", (said + "\n\n" if said else "") +
            "GRUB could not open the disk with this passphrase. Start again and choose one made only of "
            "letters and digits that are in the same place on an American keyboard, or the American "
            "keyboard.")


def run():
    gs = libcalamares.globalstorage
    root = encrypted_root(gs.value("partitions"))
    if root is None:
        return None
    layouts = [gs.value("keyboardLayout") or "us"]
    variants = [gs.value("keyboardVariant") or ""]
    if gs.value("keyboardAdditionalLayout"):
        layouts.append(gs.value("keyboardAdditionalLayout"))
        variants.append(gs.value("keyboardAdditionalVariant") or "")
    # GRUB reads an American keyboard as it is: there the second key is not needed
    american = layouts == ["us"] and variants == [""]
    env = dict(os.environ)
    lang = (gs.value("localeConf") or {}).get("LANG")
    if lang:
        env.pop("LC_ALL", None)
        env.pop("LC_MESSAGES", None)
        env["LANG"] = lang
    cmd = [TOOL, "--installer", root["device"], "--layout", ",".join(layouts),
           "--variant", ",".join(variants), "--root", gs.value("rootMountPoint") or ""]
    try:
        r = subprocess.run(cmd, input=root["luksPassphrase"], text=True, capture_output=True,
                           env=env, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        libcalamares.utils.warning(f"grubpassphrase: {e}")
        return None if american else stopped("", lang)
    libcalamares.utils.debug(f"grubpassphrase: {r.returncode} {r.stdout} {r.stderr}")
    if r.returncode == 3:                    # a character GRUB cannot receive
        return ("GRUB", r.stderr.strip())
    if r.returncode and not american:
        return stopped(r.stderr.strip(), lang)
    return None
