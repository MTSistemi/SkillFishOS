"""An encrypted disk that opens at the first question, with any keyboard.

skillfish-grub-passphrase does the work and says why; here it gets the passphrase, which
only the installer knows. It runs right after the disk is mounted and before the system is
copied: a passphrase GRUB can never receive stops the installation now, with the reason,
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
        return None
    libcalamares.utils.debug(f"grubpassphrase: {r.returncode} {r.stdout} {r.stderr}")
    if r.returncode == 3:                    # a character GRUB cannot receive
        return ("GRUB", r.stderr.strip())
    return None
