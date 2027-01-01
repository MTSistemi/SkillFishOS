# -*- coding: utf-8 -*-
u"""Shared translation dictionary of SkillFishOS.

WHY IT EXISTS
Until today each application carried its own dictionaries, one per language. With
six apps and four languages that was twenty-four dictionaries pasted into the
code; at eight languages it would be forty-eight, and every new string would have
to be touched in eight different places. Sooner or later they diverge - it is
only a matter of when.

There is a more important reason than our convenience, though. The Polish of the
apps was written by Cyryl Sochacki, who did not have write access to the
repository: he had to keep a fork and rewrite the same changes at every release of
ours. With translations in one data file per language, whoever wants to help sends
ONE FILE, not a change inside six Python sources they have never seen. With Spain
now our first non-English-speaking country, and Russia right behind, the
difference between "we can translate" and "they can translate us" is all here.

HOW IT WORKS
The keys are the ENGLISH strings, exactly as they already were in the apps'
dictionaries: `L(it, en)` looks up `en`. One file per language, common to all
apps, in /usr/share/skillfish/i18n/<language>.json.

⚠️ FOR POLISH AND UKRAINIAN THE APP STAYS THE AUTHORITY, THIS IS ONLY A FALLBACK.
Merging the dictionaries showed that "off" is translated in two different ways in
Polish - "wył." on a switch and "wyłączona" referring to a fan - and both are
right. A single dictionary would flatten such nuances into one choice, wiping out
work well done. So the app looks FIRST in its own dictionary and only then here.

The fallback is needed because each translation lived inside a single app: the
Tuner translates "Apply", the Monitor uses the same string without having it in
its own dictionary, and the Polish user read "Apply" in the Monitor. The
translation already existed, it was just in the wrong file.

⚠️ IT MUST NEVER MAKE AN APP DIE. If the file is missing, broken or unreadable,
we just go back to English: a missing translation is a nuisance, an app that does
not start is a fault.
"""
import io
import json
import os

CARTELLA = "/usr/share/skillfish/i18n"

# Italian never goes through here: it is the source language, the string already
# comes written in the code as the first argument of L().
INTERNE = ("it",)

_cache = {}


def _pulisci(codice):
    u"""Da 'ru_RU.UTF-8', 'ru-RU' o 'ru' ricava 'ru'."""
    if not codice:
        return ""
    c = str(codice).replace("-", "_").split(".")[0].split("@")[0]
    c = c.split("_")[0].strip().lower()
    # ⚠️ In hand-written locales the COUNTRY shows up in place of the language
    # ("UA" instead of "uk"): two capital letters are not a language.
    return c if c.isalpha() and len(c) == 2 else ""


def lingua(ambiente=None):
    u"""The user's language, with the standard locale order."""
    env = ambiente if ambiente is not None else os.environ
    for chiave in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        c = _pulisci((env.get(chiave) or "").split(":")[0])
        if c:
            return c
    return "en"


def carica(codice):
    u"""The dictionary of a language, or empty if missing or unreadable."""
    c = _pulisci(codice)
    if not c or c in INTERNE or c == "en":
        return {}
    if c in _cache:
        return _cache[c]
    d = {}
    percorso = os.path.join(CARTELLA, c + ".json")
    try:
        with io.open(percorso, encoding="utf-8") as f:
            dati = json.load(f)
        if isinstance(dati, dict):
            # Both the flat file and the one with a header are accepted:
            # {"_meta": {...}, "voci": {...}}
            d = dati.get("voci") if isinstance(dati.get("voci"), dict) else dati
            d = dict((k, v) for k, v in d.items()
                     if isinstance(k, str) and isinstance(v, str) and v)
    except Exception:
        d = {}
    _cache[c] = d
    return d


def disponibili():
    u"""The languages for which a file exists, in order."""
    try:
        return sorted(n[:-5] for n in os.listdir(CARTELLA) if n.endswith(".json"))
    except Exception:
        return []


def traduttore(codice=None):
    u"""Return a function tr(en) -> translated text (or the English one).

    Inside the app it is used like this:

        import sys; sys.path.insert(0, "/usr/share/skillfish")
        from i18n import traduttore
        _tr = traduttore(LANG)
        def L(it, en):
            if LANG == "it": return it
            if LANG == "pl": return PL.get(en, en)
            if LANG == "uk": return UK.get(en, en)
            return _tr(en)
    """
    d = carica(codice if codice is not None else lingua())

    def tr(en):
        return d.get(en, en) if d else en
    return tr


def L(it, en):
    u"""The sentence in the language of the person: for the command line tools."""
    c = lingua()
    return it if c == "it" else carica(c).get(en, en)


if __name__ == "__main__":
    # i18n.py <language> <English sentence>: for the shell scripts, see lang.sh.
    # Written without a new line, and as UTF-8 whatever the locale says.
    import sys
    if len(sys.argv) != 3:
        sys.exit(2)
    sys.stdout.buffer.write(carica(sys.argv[1]).get(sys.argv[2], sys.argv[2]).encode("utf-8"))
