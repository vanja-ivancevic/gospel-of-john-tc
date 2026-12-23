// Router. Addresses: #/  #/john/5  #/john/5/4?u=12-24  #/verses  #/manuscripts  #/ms/01  #/method
import { $, $$, app, load, verseHref, whereTo } from "./core.js";
import { overview } from "./overview.js";
import { chapter, verse } from "./text.js";
import { verses } from "./verses.js";
import { manuscripts, manuscript } from "./manuscripts.js";
import { method } from "./method.js";
import { places } from "./places.js";
import { find } from "./find.js";
import "./tip.js";

const SITE = "Unstable John";
let turn = 0, first = true;
history.scrollRestoration = "manual";                   // pages are drawn late, so route() restores

function match(path) {
  const p = path.split("/").filter(Boolean).map(decodeURIComponent);
  if (!p.length) return ["overview", () => overview];
  if (p[0] === "john" && p.length === 2) return ["verses", () => q => chapter(+p[1], q)];
  if (p[0] === "john" && p.length === 3) return ["verses", () => q => verse(+p[1], +p[2], q)];
  if (p[0] === "verses" && p.length === 1) return ["verses", () => verses];
  if (p[0] === "manuscripts" && p.length === 1) return ["manuscripts", () => manuscripts];
  if (p[0] === "ms" && p.length === 2) return ["manuscripts", () => q => manuscript(p[1], q)];
  if (p[0] === "places" && p.length === 1) return ["places", () => places];
  if (p[0] === "find" && p.length === 1) return [null, () => find];
  if (p[0] === "method" && p.length === 1) return ["method", () => method];
  return [null, null];
}

/** Addresses used before the redesign keep working. */
function redirect(path) {
  const old = /^\/verse\/B04K(\d+)V(\d+)$/.exec(path) ?? /^\/chapter\/(\d+)$/.exec(path);
  if (old) return old[2] ? verseHref(old[1], old[2]) : `#/john/${old[1]}`;
  return { "/families": "#/manuscripts", "/about": "#/method" }[path] ?? null;
}

async function route() {
  if (location.hash === "#app") return;                 // the skip link
  const mine = ++turn;
  const [path, query = ""] = (location.hash.slice(1) || "/").split("?");
  const moved = redirect(path);
  if (moved) return location.replace(moved);
  let nav = null, get = null;
  try { [nav, get] = match(path); } catch { /* a malformed address is no page */ }
  $$("[data-nav]").forEach(a => a.dataset.nav === nav
    ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  const back = history.state?.y;                         // set only when returning to an entry
  const slow = setTimeout(() => {
    if (mine === turn) { app.setAttribute("aria-busy", "true"); app.innerHTML = `<p class="quiet" role="status">Loading…</p>`; }
  }, 250);
  let page;
  try {
    page = get ? await get()(new URLSearchParams(query)) : null;
  } catch (e) {
    if (mine !== turn) return;
    app.removeAttribute("aria-busy");
    console.error(e);
    app.innerHTML = `<h1>This page did not load</h1><p>The data file could not be read. Check the connection and try again.</p><p><button class="btn" type="button">Try again</button></p>`;
    $("button", app).onclick = route;
    return;
  } finally { clearTimeout(slow); }
  if (mine !== turn) return;                            // a newer address won
  if (!page) page = { title: "Not found", html: `<h1>No such page</h1><p>John has 21 chapters. Go to the <a href="#/">map</a>, or type a verse such as 3:16 in the box above.</p>` };
  app.removeAttribute("aria-busy");
  app.innerHTML = page.html;
  document.title = page.title ? `${page.title} · ${SITE}` : `${SITE}: where the manuscripts of the Gospel disagree`;
  page.ready?.();
  if (back != null) window.scrollTo(0, back); else if (!page.keepScroll) window.scrollTo(0, 0);
  const h1 = $("h1", app);
  if (!first && h1 && !page.keepFocus) { h1.tabIndex = -1; h1.focus({ preventScroll: true }); }
  first = false;
}

$(".skip").onclick = e => { e.preventDefault(); app.focus(); };
const box = $("#jumpq"), msg = $("#jumpmsg");
$("#jump").onsubmit = async e => {
  e.preventDefault();
  try {
    const to = await whereTo(box.value);
    msg.hidden = true; box.value = ""; box.blur();
    location.hash = to;
  } catch (err) {
    msg.textContent = err instanceof TypeError ? "The list of chapters could not be read. Check the connection and try again." : err.message;
    msg.hidden = false;
  }
};
box.oninput = () => { msg.hidden = true; };
document.addEventListener("keydown", e => {             // ← → move between verses or chapters
  if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || !getSelection().isCollapsed || e.target.closest("input,select,textarea,.map")) return;
  const a = e.key === "ArrowLeft" ? $("[rel=prev]") : e.key === "ArrowRight" ? $("[rel=next]") : null;
  if (a) location.hash = a.getAttribute("href");
});
window.addEventListener("hashchange", route);
let timer = 0;
window.addEventListener("scroll", () => {                // each history entry remembers its place
  clearTimeout(timer);
  const here = location.href;
  timer = setTimeout(() => { if (here === location.href) history.replaceState({ y: window.scrollY }, ""); }, 120);
}, { passive: true });
document.addEventListener("click", e => {                // a quick click after scrolling must not lose it
  if (e.target.closest("a[href^='#/']")) { clearTimeout(timer); history.replaceState({ y: window.scrollY }, ""); }
}, true);
let opened = [];
window.addEventListener("beforeprint", () => { opened = $$(".fold:not([open]), .lone:not([open])", app); opened.forEach(d => { d.open = true; }); });
window.addEventListener("afterprint", () => { opened.forEach(d => { d.open = false; }); });
load("summary.json").then(s => { $("#version").textContent = `· version ${s.version.code}`; $("#version").title = `data ${s.version.data}`; }).catch(() => {});
route();
