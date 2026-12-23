// Shared pieces: loading, escaping, references, names of things.
export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
export const app = $("#app");

const cache = new Map();
export function load(path) {
  if (!cache.has(path)) {
    const p = fetch(`data/${path}`).then(r => {
      if (!r.ok) throw new Error(`${path}: ${r.status}`);
      return r.json();
    });
    p.catch(() => cache.delete(path));          // let a retry fetch again
    cache.set(path, p);
  }
  return cache.get(path);
}

export const esc = s => String(s ?? "").replace(/[&<>"']/g,
  c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const own = (o, k) => k != null && Object.hasOwn(o, k);
export const plural = (n, one, many = one + "s") => `${n.toLocaleString("en")} ${n === 1 ? one : many}`;
export const num = (x, d = 1) => x == null ? "–" : x.toFixed(d);

// ---- groups
export const GROUPS = ["Alexandrian", "f1", "f13", "Byz", "mixed", "fragment"];
export const GROUP_NAME = {
  Alexandrian: "Alexandrian", f1: "Family 1", f13: "Family 13", Byz: "Byzantine",
  mixed: "Mixed text", fragment: "Too little text",
};
export const groupKey = (keys = GROUPS) => `<div class="groups">${keys.map(g =>
  `<span><i class="g-${g}"></i>${GROUP_NAME[g]}</span>`).join("")}</div>`;

export const KIND = {
  split: "Groups read differently",
  divided: "A group is divided",
  edition: "The groups agree against the printed text",
  minor: "Minority readings",
  single: "One manuscript differs",
  spelling: "Spelling only",
  lectionary: "Opening of a church lesson",
};

// ---- witnesses
let WITS = null;
export async function witnesses() {
  if (!WITS) {
    const list = await load("witnesses.json");
    WITS = new Map(list.map(w => [w.ga, w]));
  }
  return WITS;
}
const CLASS = ga => ga[0] === "P" ? 0 : ga[0] === "0" ? 1 : ga[0] === "L" ? 3 : 2;
export const bySiglum = (a, b) => CLASS(a) - CLASS(b)
  || parseInt(a.replace(/^\D+/, ""), 10) - parseInt(b.replace(/^\D+/, ""), 10) || (a < b ? -1 : 1);
export const isEarly = (w, until) => w?.mid != null && w.mid <= until;

export function dateText(w) {
  if (w.early == null) return "undated";
  if (w.early === w.late) return String(w.early);
  if (w.late - w.early < 50) return `${w.early}–${w.late}`;
  const ord = n => n + (n % 10 === 1 && n !== 11 ? "st" : n % 10 === 2 && n !== 12 ? "nd"
    : n % 10 === 3 && n !== 13 ? "rd" : "th");
  const a = Math.floor(w.early / 100) + 1, b = Math.floor(w.late / 100) + 1;
  return a === b ? `${ord(a)} century` : `${ord(a)}–${ord(b)} century`;
}
export const wit = (ga, cls = "") => `<a href="#/ms/${encodeURIComponent(ga)}"${cls ? ` class="${cls}"` : ""}>${esc(ga)}</a>`;

/** Early witnesses first and in bold, the rest behind a toggle. */
export function witnessList(list, wits, until, fold = 14) {
  const sorted = [...list].sort(bySiglum);
  if (sorted.length <= fold) return sorted.map(g => wit(g, isEarly(wits.get(g), until) ? "early" : "")).join(" ");
  const early = sorted.filter(g => isEarly(wits.get(g), until));
  const rest = sorted.filter(g => !isEarly(wits.get(g), until));
  return `${early.map(g => wit(g, "early")).join(" ")} <details><summary>${early.length ? "and " : ""}${rest.length} ${early.length ? "later or undated" : "manuscripts, none early"}</summary>
    <div>${rest.map(g => wit(g)).join(" ")}</div></details>`;
}

/** Bar of witnesses by group, scaled to `total`. */
export function groupBar(list, wits, total) {
  const n = {};
  for (const g of list) { const k = wits.get(g)?.group ?? "fragment"; n[k] = (n[k] ?? 0) + 1; }
  const label = GROUPS.filter(g => n[g]).map(g => `${GROUP_NAME[g]} ${n[g]}`).join(", ");
  return `<div class="bar" role="img" aria-label="${esc(label || "no manuscripts")}" title="${esc(label)}">${
    GROUPS.filter(g => n[g]).map(g => `<i class="g-${g}" style="width:${100 * n[g] / total}%"></i>`).join("")}</div>`;
}

/** What a reader typed for a manuscript: "p 66", "Aleph" and "ℵ" all find one. */
export const siglum = s => {
  const t = s.replace(/\s+/g, "").toUpperCase();
  return t === "ℵ" || t === "ALEPH" ? "01" : t;
};

// ---- address
/** Change parts of the query in place, so that Back and a copied link keep the view. */
export function setQuery(changes) {
  const [path, query = ""] = location.hash.split("?"), q = new URLSearchParams(query);
  for (const [k, v] of Object.entries(changes)) if (v == null || v === "") q.delete(k); else q.set(k, v);
  history.replaceState(history.state, "", `${path || "#/"}${q.size ? `?${q}` : ""}`);
}

// ---- references
export const ref = (c, v) => `John ${c}:${v}`;
export const verseHref = (c, v, u) => `#/john/${c}/${v}${u ? `?u=${u}` : ""}`;
export const idHref = id => { const m = /K(\d+)V(\d+)/.exec(id); return verseHref(m[1], m[2]); };

/** "3:16", "John 3:16", "Jn 3.16-18", "3" -> {c, v}; throws a message a reader can act on. */
export function parseRef(text, chapters) {
  const s = text.trim().replace(/^(the\s+)?(gospel\s+of\s+)?(john|jhn|joh|jn)\b\.?/i, "").trim();
  const m = /^(\d+)(?:\s*[:.,\s]\s*(\d+))?(?:\s*[-–—].*)?$/.exec(s);
  if (!m) throw new Error("Type a chapter and verse of John, such as 3:16.");
  const c = +m[1], v = m[2] ? +m[2] : null, ch = chapters.find(x => x.c === c);
  if (!ch) throw new Error(`John has ${chapters.length} chapters.`);
  if (v != null && (v < 1 || v > ch.verses)) throw new Error(`John ${c} has ${ch.verses} verses.`);
  return { c, v };
}

/** Which colour step (0–5) a value falls in. */
export const step = (x, breaks) => { const i = breaks.findIndex(b => x <= b); return i < 0 ? breaks.length : i; };

/** Consecutive verses as ranges: 7:53–8:11. */
export function ranges(rows, order) {
  const at = new Map(order.map((v, i) => [v.id, i])), out = [];
  for (const r of [...rows].sort((a, b) => at.get(a.id) - at.get(b.id))) {
    const last = out.at(-1);
    if (last && at.get(r.id) === at.get(last.at(-1).id) + 1 && Math.abs(r.omit - last.at(-1).omit) <= 0.35 * r.omit) last.push(r);
    else out.push([r]);
  }
  return out;
}
export const rangeText = ([a, ...rest]) => {
  const b = rest.at(-1);
  return !b ? `${a.c}:${a.v}` : a.c === b.c ? `${a.c}:${a.v}–${b.v}` : `${a.c}:${a.v}–${b.c}:${b.v}`;
};

/** Sortable table. cols: {h, get, cell, n?, first?}. Re-renders itself on header clicks. */
export function table(el, { cols, rows, q = new URLSearchParams(), limit = 100, caption = "" }) {
  const asked = /^(\d+)(d?)$/.exec(q.get("sort") ?? "");       // "2d": third column, descending
  let key = asked && cols[+asked[1]] ? +asked[1] : 0, down = key === +asked?.[1] && !!asked?.[2], all = q.has("all");
  const draw = () => {
    const get = cols[key].get;
    const sorted = [...rows].sort((a, b) => {
      const x = get(a), y = get(b);
      if (x == null || y == null) return (x == null) - (y == null);      // blanks last either way
      const d = cols[key].cmp ? cols[key].cmp(x, y) : x < y ? -1 : x > y ? 1 : 0;
      return down ? -d : d;
    });
    const shown = all ? sorted : sorted.slice(0, limit);
    el.innerHTML = `<div class="scroll"><table>${caption ? `<caption>${caption}</caption>` : ""}<thead><tr>${cols.map((c, i) =>
      `<th scope="col" class="${c.n ? "n" : ""}" aria-sort="${i === key ? (down ? "descending" : "ascending") : "none"}"><button type="button" data-i="${i}">${c.h}${i === key ? (down ? " ↓" : " ↑") : ""}</button></th>`).join("")}</tr></thead>
      <tbody>${shown.map(r => `<tr>${cols.map(c => `<td${c.n ? ' class="n"' : ""}>${c.cell(r)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
      ${rows.length ? "" : `<p class="quiet">Nothing matches.</p>`}
      ${shown.length < sorted.length ? `<p><button class="btn" type="button" data-all>Show all ${sorted.length}</button></p>` : ""}`;
    $$("[data-i]", el).forEach(b => b.onclick = () => {
      const i = +b.dataset.i;
      if (i === key) down = !down; else { key = i; down = !!cols[i].first; }
      setQuery({ sort: key || down ? `${key}${down ? "d" : ""}` : null });
      draw();
      $(`[data-i="${i}"]`, el).focus();
    });
    const more = $("[data-all]", el);
    if (more) more.onclick = () => { all = true; setQuery({ all: 1 }); draw(); };
  };
  draw();
  return { update(r) { rows = r; draw(); } };
}
