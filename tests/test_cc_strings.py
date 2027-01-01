"""Every sentence of the Control Center window is in the shared dictionary.

A missing one is shown in English, so nobody notices until somebody who uses
another language does.
"""
import ast
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps" / "control-center"
DICTIONARIES = ROOT / "system" / "usr" / "share" / "skillfish" / "i18n"


def sentences():
    """The English half of every L(it, en), and where it is."""
    out = {}
    for path in [APP / "skillfish-control-center"] + sorted((APP / "sfcc").rglob("*.py")):
        for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "L" and len(n.args) == 2
                    and all(isinstance(a, ast.Constant) for a in n.args)):
                out[n.args[1].value] = "%s:%d" % (path.name, n.lineno)
    return out


@pytest.mark.parametrize("lang", ["de", "es", "fr", "pl", "pt", "ru", "uk"])
def test_the_dictionary_is_complete(lang):
    table = json.loads((DICTIONARIES / (lang + ".json")).read_text(encoding="utf-8"))
    known = sentences()
    assert len(known) > 400
    assert {where: s for s, where in known.items() if s not in table} == {}
    # a placeholder lost in translation breaks the page that formats it
    holders = re.compile(r"%(?:%|[-0-9.]*[sdfgx])")
    assert [s for s in known if holders.findall(s) != holders.findall(table[s])] == []
