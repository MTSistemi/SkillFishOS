# -*- coding: utf-8 -*-
"""The charts shared by the home page of the panel and by the telemetry page."""
import json
import os
import re
import shutil
import subprocess

import pytest

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "apps", "dashboard", "web")

# just enough of a page for telem.js: elements that remember, and a pen that writes nothing
PAGE = r"""
const made = [];
class El { constructor() { this.style = {}; this.textContent = ""; this.found = {}; }
  set innerHTML(h) { this.html = h; }
  querySelector(q) { return this.found[q] || (this.found[q] = new El()); }
  appendChild(e) { made.push(e); }
  getContext() { return new Proxy({}, { get: () => () => {}, set: () => true }); } }
const document = { createElement: () => new El() }, window = { devicePixelRatio: 1 };
const $ = (s, r) => r.querySelector(s), T = k => k, SF = { ink: () => "", c: x => x };
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_sensor_that_is_not_there_draws_nothing():
    with open(os.path.join(WEB, "telem.js"), encoding="utf-8") as f:
        charts = f.read()
    js = PAGE + charts + r"""
const push = telemCharts(new El()), seen = () => made.map((e, i) => e.style.display !== "none" ? TELEM[i].t : 0).filter(Boolean);
const label = (t, k) => { const e = made[TELEM.findIndex(s => s.t === t)];
  return [e.querySelector(`[data-s="${k}"]`).style.display !== "none", e.querySelector(`[data-k="${k}"]`).textContent]; };
const out = [seen()];
push({ cpu_temp: 50, gpu_mv: 900 }); push.draw();
out.push(seen(), label("t_temp", "vrm_temp"), label("t_volt", "cpu_mv"));
push({ cpu_temp: 50, gpu_mv: 900, vin: 12.129, gpu_a: 90.4, vrm_temp: 51 });
out.push(seen(), label("t_temp", "vrm_temp"), label("t_vin", "vin"), label("t_amp", "gpu_a"), label("t_amp", "cpu_a"));
console.log(JSON.stringify(out));"""
    run = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    always = ["t_temp", "t_load", "t_freq", "t_pow", "t_volt", "t_fan"]
    assert json.loads(run.stdout) == [always, always, [False, ""], [True, ""], always + ["t_amp", "t_vin"],
                                      [True, 51], [True, "12.13"], [True, 90], [False, ""]]


def test_every_chart_has_a_title_on_both_pages():
    def read(name):
        with open(os.path.join(WEB, name), encoding="utf-8") as f:
            return f.read()
    titles = re.findall(r'\{ t: "(t_\w+)"', read("telem.js"))
    assert len(titles) == 8
    for title in titles:
        assert re.search(r"\b%s: \{ it:" % title, read("app.js")), title
        assert re.search(r'\b%s: "' % title, read("telemetry.html")), title
