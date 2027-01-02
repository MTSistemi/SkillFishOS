// The theme of the Remote Manager.
//
// /api/theme.js gives the palettes (window.SF_THEMES) worked out by palette.py,
// the same module that colours our windows: "desktop" is whatever the machine
// is using now, any KDE colour scheme included. This file puts the chosen one on
// the page. Loaded in the head, before the body, so no page opens in the wrong
// colours first.
//
// A style sheet uses var(--gold); a canvas cannot, so it asks SF.c("#d8a849"):
// the brass tone goes in, the tone of the theme in use comes out.
var SF = (function () {
  "use strict";
  var NAMES = ["desktop", "steampunk", "abyss", "coral", "medusa", "pearl", "light"];
  var KEY = "sftheme", root = document.documentElement, now = null;
  // the meaning of each brass tone used in the drawings
  var ROLE = {
    "#d8a849": "accent", "#e8c878": "accent_hi", "#c9b184": "text2", "#9a8a70": "text2", "#f0e6d2": "text",
    "#efe6d3": "text", "#8a6a2a": "text3", "#7a6c58": "text3", "#8a7c68": "text3", "#6b5a34": "text3",
    "#3a322a": "grid", "#4a4036": "grid_hi", "#15110d": "inset", "#120e0a": "inset", "#0d0b06": "inset",
    "#241f19": "card_hi", "#1a130a": "on_accent"
  };
  var TRIPLE = { "216,168,73": "accent", "185,160,122": "text3", "21,17,13": "card", "216,90,90": "bad" };

  function rgb(h) { return [1, 3, 5].map(function (i) { return parseInt(h.substr(i, 2), 16); }); }
  function hex(v) { return "#" + v.map(function (x) { return ("0" + Math.max(0, Math.min(255, Math.round(x))).toString(16)).slice(-2); }).join(""); }
  function mix(a, b, t) { a = rgb(a); b = rgb(b); return hex(a.map(function (x, i) { return x + (b[i] - x) * t; })); }
  function lum(h) {
    var v = rgb(h).map(function (x) { x /= 255; return x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4); });
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2];
  }
  function contrast(a, b) { a = lum(a); b = lum(b); return (Math.max(a, b) + .05) / (Math.min(a, b) + .05); }
  // the colour of a line in a chart keeps its hue and moves until it can be read
  var seen = {};
  function readable(c, bg) {
    var k = c + bg;
    if (seen[k]) return seen[k];
    var end = lum(bg) < .18 ? "#ffffff" : "#000000", r = c;
    for (var i = 0; i <= 20; i++) { r = mix(c, end, i / 20); if (contrast(r, bg) >= 3) break; }
    return (seen[k] = r);
  }

  function themes() { return window.SF_THEMES || {}; }
  function choice() {
    var c = null;
    try { c = localStorage.getItem(KEY); } catch (e) { /* storage switched off: the default */ }
    return NAMES.indexOf(c) > 0 ? c : "desktop";
  }

  function vars(p) {
    var t = function (k) { return rgb(p[k]).join(","); };
    var btn = "linear-gradient(135deg," + mix(p.accent, "#ffffff", p.dark ? .16 : .06) + "," + p.accent + " 60%," + mix(p.accent, "#000000", .12) + ")";
    return {
      "bg": p.bg, "side": p.side, "panel": p.card, "panel2": p.card, "inset": p.inset, "field": p.button,
      "cream": p.text, "muted": p.text2, "dim": p.text3,
      "gold": p.accent, "gold-lt": p.accent_hi, "copper": p.accent_dim, "gold-rgb": t("accent"), "on-gold": p.on_accent,
      "line": p.border, "grid": p.grid, "grid-hi": p.grid_hi, "axis": p.text3,
      "good": p.good, "good-rgb": t("good"), "warn": p.warn, "bad": p.bad, "bad-rgb": t("bad"), "bad-text": p.bad,
      "info": p.info, "on-good": contrast("#ffffff", p.good) >= contrast("#101010", p.good) ? "#ffffff" : "#101010",
      "shade": "rgba(0,0,0," + (p.dark ? ".6" : ".35") + ")", "glass": "rgba(" + t("bg") + ",.85)",
      "btn": btn, "btn2": p.button, "btn-good": p.good, "btn-bad": mix(p.card, p.bad, .12),
      "brand": "linear-gradient(100deg," + p.accent_hi + "," + p.accent + ")"
    };
  }

  function apply() {
    var p = themes()[choice()] || null, v, k;
    // brass is what theme.css already says
    if (p && p.name === "steampunk") p = null;
    v = p ? vars(p) : null;
    if (now) for (k in now) root.style.removeProperty("--" + k);
    now = v;
    if (v) for (k in v) root.style.setProperty("--" + k, v[k]);
    root.style.colorScheme = p && !p.dark ? "light" : "dark";
    root.dataset.theme = p ? p.name : "steampunk";
    api.palette = p;
    document.querySelectorAll("[data-sfc]").forEach(function (e) { e.style.color = api.c(e.dataset.sfc); });
    window.dispatchEvent(new Event("sftheme"));
  }

  var api = {
    palette: null,
    choice: choice,
    c: function (x) {
      var p = api.palette;
      if (!p || typeof x !== "string") return x;
      if (x.charAt(0) === "#" && x.length === 7) {
        x = x.toLowerCase();
        return ROLE[x] ? p[ROLE[x]] : readable(x, p.inset);
      }
      return x.replace(/^rgba\((\d+), ?(\d+), ?(\d+),/, function (m, r, g, b) {
        var k = TRIPLE[r + "," + g + "," + b];
        return k ? "rgba(" + rgb(p[k]).join(",") + "," : m;
      });
    },
    // for a word in the colour of its line: the attributes of the element, painted
    // again when the theme changes
    ink: function (x) { return 'data-sfc="' + x + '" style="color:' + api.c(x) + '"'; },
    set: function (name) {
      try { localStorage.setItem(KEY, name); } catch (e) { /* it lasts for this page only */ }
      apply();
    },
    // the desktop has another theme: its colours are asked again
    refresh: function () {
      var s = document.createElement("script");
      s.src = "/api/theme.js?" + Date.now();
      s.onload = function () { apply(); s.remove(); };
      document.head.appendChild(s);
    },
    // text into HTML, attributes included: names of apps, networks and folders are
    // written by somebody else
    esc: function (s) {
      return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, function (c) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
      });
    },
    // One way to ask the server for all the pages. It never throws: without an answer
    // it gives {ok: false, error: "..."}, so a button always says what happened.
    ask: function (path, body) {
      var o = { credentials: "same-origin" };
      if (body) { o.method = "POST"; o.headers = { "Content-Type": "application/json" }; o.body = JSON.stringify(body); }
      return fetch(path, o).then(function (r) {
        if (r.status === 401 && window.top) window.top.location.href = "/";      // the session is over
        return r.json();
      }).catch(function () {
        var t = "The panel does not answer: check the network and try again.";
        return { ok: false, offline: true, error: typeof sfC === "function" ? sfC(t) : t };
      });
    },
    // a <select> with the themes; the words come from the page
    menu: function (el, words) {
      el.className = "theme-pick";
      el.innerHTML = "";
      NAMES.forEach(function (n) {
        if (n !== "steampunk" && !themes()[n]) return;
        var o = document.createElement("option");
        o.value = n; o.textContent = words[n] || n; el.appendChild(o);
      });
      el.value = choice();
      el.onchange = function () { api.set(el.value); };
    }
  };
  // The server answers in the language chosen in the panel.
  try {
    var la = localStorage.getItem("sflang");
    if (/^[a-z]{2}$/.test(la || "")) document.cookie = "sflang=" + la + "; path=/; max-age=31536000; SameSite=Strict; Secure";
  } catch (e) { /* no storage: the language of the browser is used */ }
  // another tab, or the window this page is framed in, changed the theme
  window.addEventListener("storage", function (e) { if (e.key === KEY) apply(); });
  apply();
  return api;
})();
