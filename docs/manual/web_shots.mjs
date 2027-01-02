// The pictures of the Remote Manager, taken by a real browser from web_demo.py.
//
//   node web_shots.mjs LANG OUTDIR BROWSER URL [NAME...]
//
// The marks of guide.json are looked up in the page, as shots.py does in the windows:
// a mark is the text of a control, or "css=SELECTOR".
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const [lang, out, browser, url, ...only] = process.argv.slice(2);
const here = fileURLToPath(new URL(".", import.meta.url));
const sleep = ms => new Promise(r => setTimeout(r, ms));
mkdirSync(out, { recursive: true });

const asked = {};
(function walk(x) {
  if (!x || typeof x !== "object") return;
  if (x.shot && x.mark) (asked[x.shot] ||= new Set()).add(typeof x.mark === "string" ? x.mark : x.mark[lang]);
  Object.values(x).forEach(walk);
})(existsSync(here + "guide.json") ? JSON.parse(readFileSync(here + "guide.json", "utf8")) : {});

const profile = mkdtempSync(join(tmpdir(), "skf-shots-"));
const port = 9400 + (process.pid % 500);
const chrome = spawn(browser, ["--headless=new", "--remote-debugging-port=" + port, "--user-data-dir=" + profile,
  "--no-first-run", "--hide-scrollbars", "about:blank"], { stdio: "ignore" });
let page;
for (let i = 0; i < 50 && !page; i++) {
  await sleep(200);
  page = await fetch(`http://127.0.0.1:${port}/json`).then(r => r.json()).then(l => l.find(t => t.type === "page")).catch(() => null);
}
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener("open", r));
let n = 0;
const waiting = new Map();
ws.addEventListener("message", e => { const m = JSON.parse(e.data); const done = waiting.get(m.id); if (typeof done === "function") done(m.result ?? m); });
const cdp = (method, params = {}) => new Promise(r => { waiting.set(++n, r); ws.send(JSON.stringify({ id: n, method, params })); });
const js = async code => (await cdp("Runtime.evaluate", { expression: code, awaitPromise: true, returnByValue: true })).result?.value;

const marks = {}, failed = [];
const find = mark => js(`(() => {
  const mark = ${JSON.stringify(mark)};
  const shown = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const w = mark.startsWith("css=") ? document.querySelector(mark.slice(4))
    : [...document.querySelectorAll("button, a, input, label, summary, h2, h3, .tab, [role=button]")]
        .find(e => shown(e) && (e.innerText || e.placeholder || "").trim() === mark);
  if (!w || !shown(w)) return null;
  const r = w.getBoundingClientRect();
  return [r.x, r.y, r.width, r.height].map(Math.round);
})()`);

async function photo(name, wide = 1280, high = 860) {
  const shot = await cdp("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(out, name + ".png"), Buffer.from(shot.data, "base64"));
  marks[name] = { size: [wide, high], marks: {} };
  for (const m of asked[name] ?? []) {
    const at = await find(m);
    if (at) marks[name].marks[m] = at; else failed.push(`${name}: ${m} is not in the picture`);
  }
}
async function open(path, wait, demo = "yes", wide = 1280, high = 860) {
  await cdp("Emulation.setDeviceMetricsOverride", { width: wide, height: high, deviceScaleFactor: 1, mobile: wide < 600 });
  for (const [name, value] of [["sflang", lang], ["demo", demo]]) await cdp("Network.setCookie", { name, value, url });
  await cdp("Page.navigate", { url: url + path });
  await sleep(1200);
  await js(`localStorage.setItem("sftheme", "steampunk")`);
  if (await js(`localStorage.getItem("sflang") !== ${JSON.stringify(lang)} && (localStorage.setItem("sflang", ${JSON.stringify(lang)}), true)`))
    await cdp("Page.reload");
  await sleep(wait);
}
const take = name => !only.length || only.includes(name);
try {
  if (take("web-login")) {
    await open("/", 2500, "login");
    await photo("web-login");
  }
  if (take("web-home") || take("web-modules")) {
    await open("/", 9000);
    await photo("web-home");
    await js(`document.querySelector("#settings-btn").click()`);
    await sleep(1500);
    await photo("web-modules");
  }
  if (take("web-theme")) {
    await open("/", 7000);
    await js(`document.querySelector("#looks .dbtn").click()`);
    await sleep(1500);
    await js(`document.querySelector("#looks").scrollIntoView({ block: "center" })`);
    await sleep(500);
    await photo("web-theme");
  }
  if (take("web-zerotier")) {
    // the card of a system where it is not installed yet
    await open("/", 5000);
    await js(`(() => { const real = window.fetch; window.fetch = (u, ...a) => String(u).endsWith("/api/zerotier")
      ? Promise.resolve(new Response('{"ok":true,"installed":false,"installing":false,"address":"","online":false,"networks":[]}')) : real(u, ...a); })()`);
    await sleep(9000);
    await js(`document.querySelector("#zti").scrollIntoView({ block: "center" })`);
    await sleep(500);
    await photo("web-zerotier");
  }
  for (const [name, page, wait] of [["web-tuner", "tuner.html", 6000], ["web-hub", "hub.html", 9000], ["web-fan", "fan.html", 5000],
    ["web-guide", "guide.html#user/snapshots/snap-back", 1500]])
    if (take(name)) {
      await open("/static/" + page, wait);
      await photo(name);
    }
  if (take("web-phone")) {
    await open("/", 7000, "yes", 420, 860);
    await photo("web-phone", 420, 860);
  }
  if (take("web-guide-phone")) {
    await open("/static/guide.html#user/snapshots/snap-back", 1500, "yes", 420, 860);
    await photo("web-guide-phone", 420, 860);
  }
} finally {
  ws.close();
  chrome.kill();
}
writeFileSync(join(out, "marks-web.json"), JSON.stringify(marks, null, 1));
await sleep(1000);
try { rmSync(profile, { recursive: true, force: true }); } catch { /* the browser is still closing: it is in the temporary folder */ }
console.log(`web ${lang}: ${Object.keys(marks).length} pictures`);
failed.forEach(f => console.log("FAILED", f));
process.exit(failed.length ? 1 : 0);
