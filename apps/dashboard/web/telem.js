// The telemetry pieces needed by two pages: the dashboard and the full-screen
// telemetry. They were inside app.js, and for the new page the short way would
// have been copying them: two copies of the same chart that diverge at the
// first touch-up.
//
// ⚠️ `$` is NOT defined here: app.js declares it with `const`, and a second
// declaration in the same global scope breaks the page before it starts.
// Whoever loads this file must already have its own.
// ⚠️ It must be loaded BEFORE app.js, which uses TELEM.

// ---------------- charts ----------------
// Round the axis to human numbers (0/1000/2000, not -160/1394/2948). Two rules
// beyond plain rounding: zero becomes the floor when the data sits near it (a MHz
// or RPM chart must never show a negative baseline), and the step comes from the
// *unpadded* range, or the padding inflates it and 3992 MHz lands on a 0-6000 axis.
function niceStep(raw) {
  if (!(raw > 0)) return 1;
  const mag = Math.pow(10, Math.floor(Math.log10(raw))), n = raw / mag;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * mag;
}

function niceScale(lo, hi, ticks) {
  // a dead-flat series must not get a wildly zoomed axis: 800/800 MHz would
  // otherwise be drawn on a 799.8-801.2 scale, amplifying nothing into noise
  if (hi - lo < Math.max(1e-9, Math.abs(hi) * 0.005)) {
    if (hi === 0) { lo = 0; hi = 1; }
    else { const band = Math.abs(hi) * 0.05; lo = hi - band; hi = hi + band; }
  }
  const nonneg = lo >= 0;
  if (nonneg && lo < hi - lo) lo = 0;
  const span = hi - lo, step = niceStep(span / Math.max(1, ticks)), pad = span * 0.06;
  let nlo = (nonneg && lo === 0) ? 0 : Math.floor((lo - pad) / step) * step;
  if (nonneg) nlo = Math.max(0, nlo);
  return { lo: nlo, hi: Math.ceil((hi + pad) / step) * step, step };
}

class Mini {
  // span: the least the y axis covers
  constructor(canvas, series, span) { this.c = canvas; this.span = span || 0;
    this.series = series; this.data = series.map(() => []); this.max = 90;
    // Per-series switches, for a chart whose legend lives outside it in clickable
    // tiles (the GDDR6 card). A hidden series leaves the y axis too, so isolating
    // one line actually zooms it instead of keeping the others' scale. Same
    // behaviour as the Chart class in skillfish-monitor: one card, two views.
    this.visibili = series.map(() => true); }
  push(vals) { vals.forEach((v, i) => { const d = this.data[i]; d.push(v == null ? (d.length ? d[d.length - 1] : 0) : v); if (d.length > this.max) d.shift(); }); this.draw(); }
  draw() {
    const cv = this.c, dpr = window.devicePixelRatio || 1, w = cv.clientWidth, h = cv.clientHeight;
    if (cv.width !== w * dpr) { cv.width = w * dpr; cv.height = h * dpr; }
    const x = cv.getContext("2d"); x.setTransform(dpr, 0, 0, dpr, 0, 0); x.clearRect(0, 0, w, h);
    let all = []; this.data.forEach((d, i) => { if (this.visibili[i] !== false) all = all.concat(d); }); if (!all.length) return;
    let least = Math.min(...all), most = Math.max(...all);
    if (most - least < this.span) { const mid = (least + most) / 2; least = mid - this.span / 2; most = mid + this.span / 2; }
    const sc = niceScale(least, most, 4);   // padding included
    let lo = sc.lo, hi = sc.hi;
    // plot area: a left gutter carries the y-axis values, otherwise the scale is unreadable
    const gx = 40, gw = Math.max(4, w - gx - 3), gy = 7, gh = Math.max(4, h - 14), span = hi - lo;
    let dec = 0;   // exactly the decimals the step needs: 0.25 -> "0.25", never "0.2"
    while (dec < 3 && Math.abs(+sc.step.toFixed(dec) - sc.step) > 1e-9) dec++;
    x.font = "10px 'DejaVu Sans Mono',monospace"; x.textAlign = "right"; x.textBaseline = "middle";
    x.lineWidth = 1;
    for (let v = lo; v <= hi + sc.step / 2; v += sc.step) {
      const yy = Math.round(gy + gh - gh * (v - lo) / span) + 0.5;
      x.strokeStyle=SF.c("rgba(216,168,73,.10)"); x.beginPath(); x.moveTo(gx, yy); x.lineTo(gx + gw, yy); x.stroke();
      x.fillStyle=SF.c("rgba(185,160,122,.8)"); x.fillText(v.toFixed(dec), gx - 6, yy);
    }
    this.data.forEach((d, i) => { if (d.length < 2 || this.visibili[i] === false) return; x.beginPath(); d.forEach((v, j) => { const px = gx + gw * j / (d.length - 1), py = gy + gh - gh * (v - lo) / span; j ? x.lineTo(px, py) : x.moveTo(px, py); }); x.strokeStyle=SF.c(this.series[i].c); x.lineWidth = 1.6; x.lineJoin = "round"; x.stroke(); });
  }
}

// Per core/thread frequency bars. `threads` is [[cpu, core, mhz|null], ...] straight
// off the telemetry stream; a null MHz means the Tuner has that thread parked.
function coreColor(t) {
  // from the quiet tone through the accent to the warm one, in the theme in use
  const p = SF.palette, hex = h => [1, 3, 5].map(i => parseInt(h.substr(i, 2), 16)),
        low = p ? hex(p.border_hi) : [0x6b, 0x5a, 0x34], mid = p ? hex(p.accent) : [0xd8, 0xa8, 0x49],
        top = p ? hex(p.warn) : [0xe0, 0x6b, 0x39],
        a = t < 0.5 ? low : mid, b = t < 0.5 ? mid : top, k = t < 0.5 ? t / 0.5 : (t - 0.5) / 0.5;
  return "rgb(" + a.map((v, i) => Math.round(v + (b[i] - v) * k)).join(",") + ")";
}

function renderCores(root, threads) {
  if (!Array.isArray(threads) || !threads.length) return;
  const bars = $(".cbars", root), axis = $(".cat", root), stat = $(".cstat", root);
  const live = threads.filter(t => t[2] != null).map(t => t[2]);
  let hi = Math.max(1000, live.length ? Math.max(...live) : 0);
  hi = Math.ceil(hi / 500) * 500;                       // round, stable scale
  if (root._n !== threads.length) {                     // rebuild only on hotplug
    root._n = threads.length;
    bars.innerHTML = threads.map(t =>
      `<div class="cbar"><span class="v"></span><span class="t"><i class="b"></i></span><span class="n">${t[1]}·${t[0]}</span></div>`).join("");
  }
  if (root._hi !== hi) {
    root._hi = hi;
    axis.innerHTML = [0, 1, 2, 3, 4].map(i =>
      `<span style="top:${i * 25}%">${Math.round(hi - hi * i / 4)}</span>`).join("");
  }
  const els = bars.children;
  threads.forEach((t, i) => {
    const el = els[i]; if (!el) return;
    const mhz = t[2], b = $(".b", el);
    el.classList.toggle("off", mhz == null);
    if (mhz == null) { $(".v", el).textContent = T("c_off"); b.style.background = ""; return; }
    const k = Math.max(0, Math.min(1, mhz / hi));
    $(".v", el).textContent = Math.round(mhz);
    b.style.height = (k * 100).toFixed(1) + "%";
    b.style.background = "linear-gradient(180deg," + coreColor(k) + " 0%, rgba(0,0,0,0) 260%)";
    b.style.borderTop = "1px solid " + coreColor(k);
  });
  if (stat) stat.innerHTML = live.length
    ? `min <b>${Math.round(Math.min(...live))}</b> · ${T("c_avg")} <b>${Math.round(live.reduce((a, v) => a + v, 0) / live.length)}</b> · max <b>${Math.round(Math.max(...live))}</b> · ${T("c_online")} <b>${live.length}/${threads.length}</b>`
    : "";
}

// The telemetry stream, for both pages. `up(true|false)` is called when the numbers
// start and stop arriving: a chart that stands still and says "live" is worse than one
// that says "stopped". The browser calls back by itself after a drop, but not when the
// server answered with an error: that one is ours to try again.
function telemStream(data, up) {
  let es = null, again = 0, over = false;
  const open = () => {
    es = new EventSource("/api/telemetry");
    es.onopen = () => up(true);
    es.onmessage = ev => { let v; try { v = JSON.parse(ev.data); } catch (e) { return; } data(v); };
    es.onerror = () => {
      if (over) return;
      up(false);
      if (es.readyState === 2) { clearTimeout(again); again = setTimeout(open, 5000); }
    };
  };
  open();
  return { close() { over = true; clearTimeout(again); es.close(); } };
}

const TELEM = [
  { t: "t_temp", u: "°C", s: [{ k: "cpu_temp", l: "CPU", c: "#e8c878" }, { k: "gpu_temp", l: "GPU", c: "#e07b39" },
                             { k: "vrm_temp", l: "VRM", c: "#e88fb0", rare: true }] },
  { t: "t_load", u: "%", s: [{ k: "cpu_load", l: "CPU", c: "#5fd24f" }, { k: "gpu_util", l: "GPU", c: "#49b6e0" }] },
  { t: "t_freq", u: "MHz", s: [{ k: "cpu_mhz", l: "CPU", c: "#9bd24f" }, { k: "gpu_freq", l: "GPU", c: "#49b6e0" }] },
  { t: "t_pow", u: "W", s: [{ k: "apu_power", l: "APU", c: "#d8a849" },
                            { k: "cpu_power", l: "CPU", c: "#9bd24f" },
                            { k: "gpu_power", l: "GPU", c: "#49b6e0" }] },
  { t: "t_volt", u: "mV", s: [{ k: "gpu_mv", l: "GPU", c: "#c98be0" }, { k: "cpu_mv", l: "CPU", c: "#e8a878" }] },
  { t: "t_fan", u: "RPM", s: [{ k: "fan", l: "FAN", c: "#d8a849" }] },
  // the voltage regulators of the BC-250, from kernel 7.4.1 on
  { t: "t_amp", u: "A", s: [{ k: "cpu_a", l: "CPU", c: "#9bd24f", rare: true }, { k: "gpu_a", l: "GPU", c: "#49b6e0", rare: true }] },
  { t: "t_vin", u: "V", span: 1, s: [{ k: "vin", l: "12 V", c: "#d8a849", rare: true }] },
];

function telemText(unit, v) {
  return unit === "V" ? v.toFixed(2) : Math.abs(v) >= 10 ? Math.round(v) : v.toFixed(2);
}

// The charts of both pages, drawn inside `box`. Returns what to call with each
// sample; its draw() is for when the page changes size. A `rare` reading is one that not every machine has: its line, and its
// chart when it has nothing else, appear with the first value.
function telemCharts(box) {
  const charts = TELEM.map(spec => {
    const el = document.createElement("div"); el.className = "chart";
    const labels = spec.s.map(s =>
      `<span ${SF.ink(s.c)} data-s="${s.k}">${s.l} <b class="val" data-k="${s.k}">–</b></span>`).join(" ");
    el.innerHTML = `<div class="lab"><span>${T(spec.t)} (${spec.u})</span><span>${labels}</span></div><canvas></canvas>`;
    box.appendChild(el);
    const m = new Mini($("canvas", el), spec.s, spec.span);
    // no line before the first value: it would say zero, and nobody measured zero
    m.visibili.fill(false);
    spec.s.filter(s => s.rare).forEach(s => { $(`[data-s="${s.k}"]`, el).style.display = "none"; });
    if (spec.s.every(s => s.rare)) el.style.display = "none";
    return { spec, m, el };
  });
  const push = v => charts.forEach(({ spec, m, el }) => {
    spec.s.forEach((s, i) => {
      if (v[s.k] == null) return;
      if (!m.visibili[i]) {
        m.visibili[i] = true; m.data[i] = m.data[i].map(() => v[s.k]);
        el.style.display = $(`[data-s="${s.k}"]`, el).style.display = "";
      }
      $(`[data-k="${s.k}"]`, el).textContent = telemText(spec.u, v[s.k]);
    });
    m.push(spec.s.map(s => v[s.k]));
  });
  push.draw = () => charts.forEach(c => c.m.draw());
  return push;
}
