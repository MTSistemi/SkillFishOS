"""ai_fit: whether a model fits in the memory the GPU and the programs of the board share."""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GB = 1 << 30
MIB = 1 << 20


@pytest.fixture()
def fit(monkeypatch):
    """A BC-250 with 14.8 GB of RAM, 11 free, and the limits of the real one."""
    monkeypatch.syspath_prepend(str(ROOT / "system/usr/share/skillfish"))
    monkeypatch.delitem(sys.modules, "ai_fit", raising=False)
    import ai_fit
    monkeypatch.setattr(ai_fit.hwmon, "is_bc250", lambda: True)
    monkeypatch.setattr(ai_fit, "_ram", lambda: (15200 * MIB, 11 * GB))
    monkeypatch.setattr(ai_fit, "_gpu", lambda: (512 * MIB, 128 * MIB, 13824 * MIB))
    monkeypatch.setattr(ai_fit, "_engines", list)
    monkeypatch.setattr(ai_fit, "on_disk", lambda: [
        {"file": "/m/Big-Q6.gguf", "nome": "Big-Q6", "byte": 21 * GB},
        {"file": "/m/Mid-Q4.gguf", "nome": "Mid-Q4", "byte": 12 * GB},
        {"file": "/h/hub/models--org--Mid-GGUF/snapshots/1/Mid-Q8.gguf", "nome": "Mid-Q8", "byte": 13 * GB},
        {"file": "/h/hub/models--org--Mid-GGUF/snapshots/1/Mid-Q2.gguf", "nome": "Mid-Q2", "byte": 4 * GB}])
    return ai_fit


def test_a_model_larger_than_the_board_is_refused(fit):
    sentence, size, limit = fit.refusal("Big-Q6")
    assert sentence == fit.NEVER and size == "22.5" and limit == "14.5"


def test_a_low_limit_of_the_gpu_is_told_from_a_small_board(fit, monkeypatch):
    monkeypatch.setattr(fit, "_gpu", lambda: (512 * MIB, 128 * MIB, 6 * GB))
    sentence, size, limit = fit.refusal("Mid-Q4")
    assert sentence == fit.MORE_GPU and (size, limit) == ("12.9", "6.4")
    assert fit.refusal("Big-Q6")[0] == fit.NEVER            # no limit makes room for this one


def test_a_model_that_fits_only_with_the_desktop_closed_says_so(fit, monkeypatch):
    sentence, size, free = fit.refusal("Mid-Q4")
    assert sentence == fit.NOT_NOW and (size, free) == ("12.9", "11.7")
    monkeypatch.setattr(fit, "_ram", lambda: (15200 * MIB, 14 * GB))
    assert fit.refusal("Mid-Q4") is None


def test_the_memory_of_the_model_in_use_comes_back_when_it_changes(fit, monkeypatch):
    monkeypatch.setattr(fit, "_ram", lambda: (15200 * MIB, 5 * GB))
    monkeypatch.setattr(fit, "_engines", lambda: [("7", ["/b/llama-server", "-m", "/m/Other.gguf"])])
    monkeypatch.setattr(fit, "_held", lambda pid: 8 * GB)
    assert fit.refusal("Mid-Q4") is None


def test_the_model_in_use_is_never_refused(fit, monkeypatch):
    monkeypatch.setattr(fit, "_engines", lambda: [("7", ["llama-server", "-m", "/m/Mid-Q4.gguf"])])
    monkeypatch.setattr(fit, "_held", lambda pid: 0)
    assert fit.refusal("Mid-Q4") is None


def test_the_name_of_a_repository_finds_its_files(fit):
    assert fit.refusal("org/Mid-GGUF") is None              # the smallest one fits
    assert fit.refusal("org/Mid-GGUF:Q8")[1] == "14.0"
    for unknown in ("org/Gone-GGUF", "nothing", "", None):
        assert fit.refusal(unknown) is None


def test_elsewhere_nothing_is_refused(fit, monkeypatch):
    monkeypatch.setattr(fit.hwmon, "is_bc250", lambda: False)
    assert fit.largest() == 0 and fit.refusal("Big-Q6") is None


def test_the_open_files_of_one_client_are_counted_once(fit, monkeypatch, tmp_path):
    for n, client in (("3", 1), ("4", 1), ("5", 2)):
        (tmp_path / n).write_text("drm-client-id:\t%d\ndrm-memory-vram:\t1024 KiB\ndrm-memory-gtt: \t2048 KiB\n" % client)
    (tmp_path / "6").write_text("pos:\t0\n")
    monkeypatch.setattr(fit.glob, "glob", lambda p: [str(f) for f in sorted(tmp_path.iterdir())])
    assert fit._held("7") == 6 * MIB


def test_every_language_keeps_the_two_numbers(fit):
    for file in sorted((ROOT / "system/usr/share/skillfish/i18n").glob("??.json")):
        words = json.loads(file.read_text(encoding="utf-8"))
        for sentence in (fit.NEVER, fit.NOT_NOW):
            assert words[sentence].count("%s") == 2, file.name


@pytest.mark.parametrize("unit", ["skillfish-unsloth", "skillfish-llama"])
def test_when_the_memory_ends_the_engine_goes_and_not_the_desktop(unit):
    text = (ROOT / "system/etc/systemd/system" / (unit + ".service")).read_text(encoding="utf-8")
    assert "\nOOMScoreAdjust=900\n" in text
