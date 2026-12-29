"""The anticipation of the fan daemon: quick to rise, slow to fall, never bouncing."""
import importlib.machinery
import importlib.util
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture()
def fan(monkeypatch):
    monkeypatch.syspath_prepend(os.path.join(ROOT, "system/usr/share/skillfish"))
    path = os.path.join(ROOT, "apps/fan/skillfish-fand")
    loader = importlib.machinery.SourceFileLoader("skillfish_fand_test", path)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("skillfish_fand_test", loader))
    sys.dont_write_bytecode = True
    loader.exec_module(module)
    monkeypatch.setattr(module, "CONF", "/nonexistent/ventola.json")
    return module


def play(module, temps, watts):
    """Feed one sample per second and return the duties, as the daemon would."""
    d = module.Demone()
    d.conf["curva"] = [(45, 20), (60, 30), (70, 45), (80, 70), (88, 100)]
    d.conf["minimo"] = 20
    out = []
    for n, (t, w) in enumerate(zip(temps, watts)):
        now = 1000.0 + n
        d.storia_t.append((now, t))
        d.storia_w.append((now, w))
        d.ultimo_duty = d.decidi(t, now, False)
        out.append(d.ultimo_duty)
    return out


def test_a_load_that_wobbles_does_not_make_the_fan_bounce(fan):
    # Recorded on the BC-250 with a language model: 150, 175, 160 W for ever.
    watts = [150, 175, 160] * 40
    temps = [75, 75.4, 75.1] * 40
    duty = play(fan, temps, watts)[30:]
    assert max(duty) - min(duty) < 3
    assert duty[-1] < 65


def test_a_load_that_starts_is_anticipated_at_once(fan):
    duty = play(fan, [50.0] * 30 + [51.0] * 4, [30] * 30 + [170] * 4)
    assert duty[29] < 25
    assert duty[31] > duty[29] + 3


def test_the_anticipation_has_a_ceiling(fan):
    # The hot spot jumps 20 degrees in one second when the GPU wakes up.
    d = fan.Demone()
    d.storia_t = [(1000.0 + n, 50.0 + 20 * n) for n in range(3)]
    d.storia_w = []
    d.decidi(60.0, 1002.0, False)
    assert 0 < d.anticipation <= fan.ANTICIPATION_MAX


def test_the_fan_slows_down_gradually(fan):
    duty = play(fan, [85.0] * 30 + [50.0] * 60, [170] * 30 + [30] * 60)
    drops = [a - b for a, b in zip(duty, duty[1:])]
    assert max(drops) <= fan.SLOWDOWN + 0.01
    assert duty[-1] < 40


def test_an_emergency_and_a_lost_sensor_do_not_wait(fan):
    d = fan.Demone()
    d.ultimo_duty = 20.0
    assert d.decidi(95.0, 1000.0, False) == 100.0
    assert d.decidi(None, 1001.0, False) == 100.0


def test_switched_off_it_only_follows_the_curve(fan):
    d = fan.Demone()
    d.conf["predittivo"] = dict(d.conf["predittivo"], attivo=False)
    d.storia_t = [(1000.0 + n, 40.0 + 5 * n) for n in range(6)]
    d.decidi(65.0, 1005.0, False)
    assert d.anticipation == 0.0
