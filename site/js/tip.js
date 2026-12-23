// One tooltip for the whole site. Bars carry their text in data-tip; charts look for the nearest mark.
import { $ } from "./core.js";

const tip = document.createElement("div");
tip.className = "tip";
tip.hidden = true;
tip.setAttribute("aria-hidden", "true");              // every tip repeats what its element's label says
document.body.append(tip);
let owner = null, held = false;

/** Show `html` centred over the box {left, right, top, bottom}, kept inside the window. */
export function show(html, box, el, hold = false) {
  tip.innerHTML = html;
  tip.hidden = false;
  tip.classList.toggle("held", hold);
  owner = el; held = hold;
  const w = tip.offsetWidth, h = tip.offsetHeight, mid = (box.left + box.right) / 2;
  tip.style.left = `${Math.max(8, Math.min(mid - w / 2, document.documentElement.clientWidth - w - 8))}px`;
  tip.style.top = `${box.top - h - 8 < 8 ? box.bottom + 8 : box.top - h - 8}px`;
}
export function hide() { tip.hidden = true; owner = null; held = false; }

const target = e => e.target.closest?.("[data-tip]");
const point = (el, e) => {                             // the group under the pointer in bold
  const g = e.target.dataset?.g;
  tip.querySelectorAll("[data-g]").forEach(r => r.classList.toggle("here", r.dataset.g === g));
};
document.addEventListener("pointerover", e => {
  if (e.pointerType === "touch") return;
  const el = target(e);
  if (el) { if (el !== owner) show(el.dataset.tip, el.getBoundingClientRect(), el); point(el, e); }
  else if (owner?.dataset?.tip && !held) hide();
});
document.addEventListener("focusin", e => { const el = target(e); if (el?.matches(":focus-visible")) show(el.dataset.tip, el.getBoundingClientRect(), el); });
document.addEventListener("focusout", e => { if (target(e) === owner) hide(); });
document.addEventListener("click", e => {
  const el = target(e);
  if (el) { if (owner === el && held) hide(); else { show(el.dataset.tip, el.getBoundingClientRect(), el, true); point(el, e); } }
  else if (held && !tip.contains(e.target) && !owner?.contains?.(e.target)) hide();
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape") return hide();
  if ((e.key === "Enter" || e.key === " ") && e.target.matches?.("[role=button][data-tip]")) {     // as a button does
    e.preventDefault();
    e.target.click();
  }
});
window.addEventListener("scroll", hide, { passive: true });
window.addEventListener("hashchange", hide);

/** Tooltips for the marks of a chart: the nearest one within 24 px answers. marks: {x, y, href}. */
export function nearest(svg, marks, html, mark = () => {}) {
  const find = e => {
    const m = svg.getScreenCTM(), k = m.a;
    let best = null, far = 24;
    for (const p of marks) {
      const d = Math.hypot(p.x * k + m.e - e.clientX, p.y * k + m.f - e.clientY);
      if (d < far) { far = d; best = p; }
    }
    return best && { p: best, x: best.x * k + m.e, y: best.y * k + m.f };
  };
  const at = (f, hold) => {
    const link = hold ? `<a href="${f.p.href}">Open</a>` : "";
    show(html(f.p) + link, { left: f.x, right: f.x, top: f.y - 6, bottom: f.y + 6 }, svg, hold);
    mark(f.p); svg.style.cursor = "pointer";
  };
  const off = () => { hide(); mark(null); svg.style.cursor = ""; };
  svg.onpointermove = e => { if (e.pointerType === "touch") return; const f = find(e); if (f) at(f, false); else off(); };
  svg.onpointerleave = e => { if (e.pointerType !== "touch") off(); };
  svg.onclick = e => {                                 // a tap explains and offers the link; a click opens
    const f = find(e);
    if (e.target.closest("a")) e.preventDefault();
    if (!f) return off();
    if (e.pointerType === "touch") at(f, true); else location.hash = f.p.href;
  };
}
