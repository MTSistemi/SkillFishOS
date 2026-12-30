// The icons of the panel.
//
// The texts and the list of the modules name an icon with an emoji. Every system draws
// those in its own way and in its own colours, which no theme can change, so here each
// one becomes a line drawing in the colour of the text around it. An emoji without a
// drawing stays as it is.
"use strict";
(function () {
  var D = {
    chart: "M4 20V10M10 20V4M16 20v-7M21 20H3",
    cube: "M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9",
    sliders: "M5 4v5M5 13v7M12 4v9M12 17v3M19 4v2M19 10v10M3 11h4M10 15h4M17 8h4",
    dials: "M7 8a3 3 0 1 0 0 .01M17 8a3 3 0 1 0 0 .01M7 5v3M19 9.5l-2-1.5M4 17h16M8 15v4M15 15v4",
    fan: "M12 12m-1.6 0a1.6 1.6 0 1 0 3.2 0a1.6 1.6 0 1 0-3.2 0M12 10.4C9 8 10 3 13.5 3.5S15 9 12.9 10.7M13.4 12.8c3.700-1 6.600 3 4.600 5.600s-6-1-5.300-4.900M10.600 12.900C9.500 16.500 4.500 16.700 3.800 13.500s3.900-4.300 6.700-2.200",
    clock: "M12 3a9 9 0 1 0 .01 0M12 7v5l3.500 2",
    pad: "M7.500 7h9a5 5 0 0 1 4.800 6.300l-.8 3a2.300 2.300 0 0 1-4 .8L15 15H9l-1.500 2.100a2.300 2.300 0 0 1-4-.8l-.8-3A5 5 0 0 1 7.500 7zM8 9.500v3M6.500 11h3M15.500 10.200v.01M17.500 12v.01",
    window: "M4 4h16v16H4zM4 9h16M12 9v11",
    box: "M4 8l8-4 8 4v8l-8 4-8-4zM4 8l8 4 8-4M12 12v8M8 6l8 4",
    page: "M6 3h9l4 4v14H6zM15 3v4h4M9 12h7M9 16h7",
    rocket: "M12 3c4 2.500 5 7 3.500 12h-7C7 10 8 5.500 12 3zM8.500 11L5 14v4l3.500-3M15.500 11l3.500 3v4l-3.500-3M12 8.500v.01M10.500 18v3M13.500 18v3",
    screen: "M3 5h18v11H3zM9 20h6M12 16v4",
    keyboard: "M3 7h18v10H3zM6.500 10.500v.01M10 10.500v.01M13.500 10.500v.01M17 10.500v.01M8 14h8",
    chip: "M7 7h10v10H7zM10 10h4v4h-4zM9 7V4M15 7V4M9 20v-3M15 20v-3M7 9H4M7 15H4M20 9h-3M20 15h-3",
    pulse: "M3 12h4l2.500-6 4 12 2.500-6h5",
    gear: "M12 9a3 3 0 1 0 .01 0M12 3v3M12 18v3M3 12h3M18 12h3M5.600 5.600l2.200 2.200M16.200 16.200l2.200 2.200M5.600 18.400l2.200-2.200M16.200 7.800l2.200-2.200",
    battery: "M3 8h15v8H3zM21 11v2M6 11v2M9.500 11v2M13 11v2",
    globe: "M12 3a9 9 0 1 0 .01 0M3 12h18M12 3c-5 5-5 13 0 18M12 3c5 5 5 13 0 18",
    tools: "M14 6a4 4 0 0 0-5 5l-5.500 5.500 3 3L12 14a4 4 0 0 0 5-5l-2.500 2.500-3-3z",
    drop: "M12 3c4 5 6 8 6 11a6 6 0 0 1-12 0c0-3 2-6 6-11zM9 14a3 3 0 0 0 3 3",
    film: "M3 5h18v14H3zM10 9l5 3-5 3z",
    pen: "M4 20l1-4L16 5l3 3L8 19zM14 7l3 3",
    books: "M5 4h4v16H5zM9 6h4v14H9zM13.500 7l3.800-1 3.200 13-3.800 1z",
    book: "M12 6C9.500 4.500 6.500 4 3 4v14c3.500 0 6.500.5 9 2 2.500-1.500 5.500-2 9-2V4c-3.500 0-6.500.5-9 2zM12 6v14",
    kit: "M3 9h18v11H3zM9 9V5h6v4M3 14h18M12 12.500v3",
    folder: "M3 6h6l2 2.500h10V19H3z",
    warn: "M12 4l9 16H3zM12 10v4M12 17v.01",
    back: "M5 5v5h5M5.500 10a7.300 7.300 0 1 1-.7 4.500",
    restart: "M19 6v5h-5M18.600 11A7 7 0 1 0 19 14",
    off: "M12 3v8M7 6.500a7.500 7.500 0 1 0 10 0",
    disk: "M4 4h12l4 4v12H4zM8 4v5h7V4M7 20v-6h10v6",
    bolt: "M13 3L5 14h6l-1 7 8-11h-6z",
    grid: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
    copy: "M8 8h12v12H8zM16 8V4H4v12h4",
    wifi: "M3 9.500a13 13 0 0 1 18 0M6 13a8.500 8.500 0 0 1 12 0M9 16.300a4.300 4.300 0 0 1 6 0M12 19.500v.01",
    plug: "M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4",
    chat: "M4 5h16v11H11l-5 4v-4H4z",
    wide: "M14 4h6v6M10 20H4v-6M20 4l-6.500 6.500M4 20l6.500-6.500",
    close: "M6 6l12 12M18 6L6 18",
    plus: "M12 5v14M5 12h14",
    down: "M6 9l6 6 6-6",
    right: "M9 6l6 6-6 6",
    grip: "M5 7h14M5 12h14M5 17h14",
    play: "M8 5l11 7-11 7z"
  };
  var E = {
    "📊": "chart", "🧊": "cube", "🎚": "sliders", "🎛": "dials", "🌀": "fan", "🕒": "clock", "🎮": "pad",
    "🪟": "window", "📦": "box", "📜": "page", "🚀": "rocket", "🖥": "screen", "⌨": "keyboard", "🧠": "chip",
    "🩺": "pulse", "⚙": "gear", "🔋": "battery", "🌐": "globe", "🛠": "tools", "🎨": "drop", "🎬": "film",
    "📝": "pen", "📚": "books", "📖": "book", "🧰": "kit", "🗂": "folder", "⚠": "warn", "🔄": "restart", "⟳": "restart",
    "↻": "restart", "↺": "back", "⏻": "off", "💾": "disk", "⚡": "bolt", "🔢": "grid", "🧩": "grid", "📋": "copy",
    "📶": "wifi", "🔌": "plug", "💬": "chat", "⤢": "wide", "✕": "close", "➕": "plus", "▾": "down", "▸": "right",
    "⠿": "grip", "▶": "play"
  };
  var RE = new RegExp("(" + Object.keys(E).join("|") + ")\uFE0F?", "u");
  // text the user or a program wrote is not touched, and an <option> holds only text
  var SKIP = /^(SCRIPT|STYLE|TEXTAREA|PRE|OPTION|TITLE|svg)$/;
  var NS = "http://www.w3.org/2000/svg";

  function draw(name) {
    var s = document.createElementNS(NS, "svg"), p = document.createElementNS(NS, "path");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("class", "ico");
    s.setAttribute("aria-hidden", "true");
    p.setAttribute("d", D[name]);
    s.appendChild(p);
    return s;
  }
  function text(node) {
    var m;
    while ((m = RE.exec(node.data))) {
      var rest = node.splitText(m.index);
      rest.data = rest.data.slice(m[0].length);
      rest.parentNode.insertBefore(draw(E[m[1]]), rest);
      node = rest;
    }
  }
  function walk(root) {
    if (root.nodeType === 3) { if (root.parentNode && !SKIP.test(root.parentNode.nodeName) && RE.test(root.data)) text(root); return; }
    if (root.nodeType !== 1 || SKIP.test(root.nodeName) || root.classList.contains("raw")) return;
    // a copy of the list: the drawings are added to it while going through
    Array.prototype.slice.call(root.childNodes).forEach(walk);
  }
  SF.icon = function (name) { return draw(name).outerHTML; };
  new MutationObserver(function (list) {
    list.forEach(function (m) { m.addedNodes.forEach(function (n) { if (n.isConnected) walk(n); }); });
  }).observe(document.documentElement, { childList: true, subtree: true });
  if (document.body) walk(document.body);
})();
