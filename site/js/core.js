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
/** A group's name with its colour. */
export const grp = g => `<span class="grp"><i class="g-${g}"></i>${GROUP_NAME[g]}</span>`;
export const groupKey = (keys = GROUPS) => `<div class="groups">${keys.map(grp).join("")}</div>`;
export const ABOUT = {
  Alexandrian: "The oldest substantial copies and those that read like them.",
  f1: "Copies descended from one lost ancestor, named after manuscript 1.",
  f13: "Copies descended from another, named after manuscript 13.",
  Byz: "The text most later copies share: they have the Byzantine reading at four of every five places where it differs from the early Alexandrian copies.",
  mixed: "Copies that side with neither often enough. They are listed and counted, and cast no vote as a group. Codex Bezae (05), often called “Western”, is here too.",
  fragment: "Papyri, damaged books, replacement leaves and lectionaries with too few of those places to tell.",
};
export const whoAreThey = () => `<details class="who-are"><summary>Who are the groups?</summary><dl>${GROUPS.map(g =>
  `<div><dt>${grp(g)}</dt><dd>${ABOUT[g]}</dd></div>`).join("")}</dl><p class="small"><a href="#/method?s=groups">How manuscripts are placed</a></p></details>`;

/** Kinds of change that can alter the sense. */
export const SENSE = new Set(["word", "added", "omitted", "rewritten"]);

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

export const ord = n => n + (n % 10 === 1 && n !== 11 ? "st" : n % 10 === 2 && n !== 12 ? "nd"
  : n % 10 === 3 && n !== 13 ? "rd" : "th");
const PART = { "0-24": "early", "25-49": "2nd quarter of the", "50-74": "3rd quarter of the", "75-99": "late",
  "0-49": "1st half of the", "50-99": "2nd half of the", "25-74": "middle of the", "40-60": "middle of the", "0-99": "" };
/** A range of years in the words palaeographers use: "2nd half of the 4th century". */
export function dateText(w) {
  if (w.early == null) return "undated";
  if (w.early === w.late) return String(w.early);
  if (w.late - w.early < 10) return `${w.early}–${w.late}`;
  const a = Math.floor(w.early / 100) + 1, b = Math.floor(w.late / 100) + 1, x = w.early % 100, y = w.late % 100;
  if (a === b) return own(PART, `${x}-${y}`) ? `${PART[`${x}-${y}`]} ${ord(a)} century`.trim() : `${w.early}–${w.late}`;
  if (x === 0 && y === 99) return `${ord(a)}–${ord(b)} century`;
  if (b === a + 1 && x === 75 && y === 24) return `around ${w.late - 24}`;
  if (b === a + 1 && x === 50 && y === 49) return `mid-${ord(a)} to mid-${ord(b)} century`;
  return `${w.early}–${w.late}`;
}
/** What kind of book a number stands for. */
export const typeOf = ga => { const k = WITS?.get(ga)?.kind ?? "manuscript"; return k[0].toUpperCase() + k.slice(1); };
export const shortName = w => (w.name ?? "").replace(/\s*\(.*\)$/, "");
/** "Codex Sinaiticus (01)", "Minuscule 1582". */
export const fullName = w => w.of ? `${w.ga}, replacement leaves of ${w.of}` : w.name ? `${shortName(w)} (${w.ga})` : `${typeOf(w.ga)} ${w.ga}`;
export const wit = (ga, cls = "", unsure = false) => {
  const w = WITS?.get(ga), t = w ? `${w.name ? `${shortName(w)}, ` : ""}${dateText(w)}${unsure ? ". Letters damaged here, reading probable" : ""}` : "";
  const c = `${cls}${unsure ? " vid" : ""}`.trim();
  return `<a href="#/ms/${encodeURIComponent(ga)}"${c ? ` class="${c}"` : ""}${t ? ` title="${esc(t)}"` : ""}>${esc(ga)}${unsure ? `<span aria-hidden="true">?</span><span class="sr"> uncertain</span>` : ""}</a>`;
};

/** A corrector's siglum in words: 01Cca -> manuscript 01, hand Cca; C* is the copyist's own correction. */
export function corrector(raw) {
  const m = /^(P\d+|L\d+|\d+)(S\d*)?(?:-([^C*]+?))?(secunda|C(?:ca|cb\d*|sm|[abcd]|\d+)?\*?A?|[A-K]\d*)?([rV]*)$/.exec(raw);
  if (!m) return { ga: null, raw, own: false, text: esc(raw) };
  const [, ga, sup = "", place, letters = "", flags] = m;
  const hand = ga === "05" ? letters : letters.replace(/A$/, "");       // A marks an alternative reading; in 05 it is a man
  const of = WITS?.has(ga + sup) ? ga + sup : ga, known = WITS?.get(of)?.hands_when ?? {};
  const when = h => known[h] ? `, ${known[h]}` : "";
  const own = hand.includes("*");
  const named = !own && hand && (hand !== "C" || ga === "05");          // C is one man’s name in 05 only
  return { ga: of, raw, own, text: `${wit(of)}${sup && of === ga ? ` (hand ${sup}${when(sup)})` : named ? ` (${hand === "secunda" ? "second hand" : `hand ${esc(hand)}`}${when(hand)})` : ""}${place ? (ga[0] === "L" ? " (one lesson)" : " (one of its copies)") : ""}${flags.includes("V") ? " (probably)" : ""}` };
}

/** Later witnesses, one row for each group. */
const byGroup = (list, wits, vid) => GROUPS.map(g => [g, list.filter(x => (wits.get(x)?.group ?? "fragment") === g)]).filter(([, l]) => l.length)
  .map(([g, l]) => `<div class="wg"><span>${grp(g)} ${l.length}</span><div>${l.map(x => wit(x, "", vid.has(x))).join(" ")}</div></div>`).join("");

/** Early witnesses first and in bold, the rest behind a toggle. */
export function witnessList(list, wits, until, fold = 14, unsure = []) {
  const vid = new Set(unsure);
  const sorted = [...list].sort(bySiglum);
  if (sorted.length <= fold) return sorted.map(g => wit(g, isEarly(wits.get(g), until) ? "early" : "", vid.has(g))).join(" ");
  const early = sorted.filter(g => isEarly(wits.get(g), until));
  const rest = sorted.filter(g => !isEarly(wits.get(g), until));
  return `${early.map(g => wit(g, "early", vid.has(g))).join(" ")} <details><summary>${early.length ? "and " : ""}${rest.length} ${early.length ? "later or undated" : "manuscripts, none early"}</summary>
    ${byGroup(rest, wits, vid)}</details>`;
}

/** How many of a list belong to each group. */
export function tally(list, wits) {
  const n = {};
  for (const g of list) { const k = wits.get(g)?.group ?? "fragment"; n[k] = (n[k] ?? 0) + 1; }
  return n;
}

/** Bar of witnesses by group, scaled to `total`. `all` is the tally of everyone at the place, so that the
    tooltip can say "6 of 7 Alexandrian". */
export function groupBar(list, wits, total, all, name = "") {
  const n = tally(list, wits), on = GROUPS.filter(g => n[g]);
  const label = `${name ? `${name}: ` : ""}${list.length} of ${total} manuscripts. ${on.map(g => `${GROUP_NAME[g]} ${n[g]} of ${all[g]}`).join(", ")}`;
  const tip = `<b>${list.length} of ${total} manuscripts</b><table>${on.map(g =>
    `<tr data-g="${g}"><td>${grp(g)}</td><td>${n[g]} of ${all[g]}</td></tr>`).join("")}</table>`;
  return `<button type="button" class="bar" aria-label="${esc(label)}" data-tip="${esc(tip)}"><span>${
    on.map(g => `<i class="g-${g}" data-g="${g}" style="width:${100 * n[g] / total}%"></i>`).join("")}</span></button>`;
}

/** What a reader typed for a manuscript: "p 66", "Aleph" and "ℵ" all find one. */
export const siglum = s => {
  const t = s.replace(/^\s*GA\b/i, "").replace(/\s+/g, "").toUpperCase();
  return t === "ℵ" || t === "ALEPH" ? "01" : t;
};

/** A longer phrase that most copies keep as a whole while changing words inside it. */
export const keeps = r => r.base && r.exact != null && r.exact < r.n;
export const KEPT = "<i>phrase not changed as a whole</i>";

/** English meaning of a reading. Square brackets hold context from the verse. */
export const gloss = g => g ? `<span class="gloss">${esc(g).replace(/\[(.+?)\]/g, "<i>$1</i>")}</span>` : "";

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
  const s = text.trim().replace(/(\d)[abc]$/, "$1").replace(/^(the\s+)?(gospel\s+of\s+)?(john|jhn|joh|jn)\b\.?/i, "").trim();
  const m = /^(\d+)(?:\s*[:.,\s]\s*(\d+))?(?:\s*[-–—].*)?$/.exec(s);
  if (!m) throw new Error("Type a chapter and verse of John, such as 3:16.");
  const c = +m[1], v = m[2] ? +m[2] : null, ch = chapters.find(x => x.c === c);
  if (!ch) throw new Error(`John has ${chapters.length} chapters.`);
  if (v != null && (v < 1 || v > ch.verses)) throw new Error(`John ${c} has ${ch.verses} verses.`);
  return { c, v };
}

/** Where a typed text leads: a verse, a chapter, a manuscript, or the search page. Numbers up to the last
    chapter are chapters; 01 and 33 are manuscripts. Throws, in words, for a verse John does not have. */
export async function whereTo(text) {
  const [{ chapters }, wits] = await Promise.all([load("summary.json"), witnesses()]);
  const words = text.trim(), ga = siglum(words), chapter = /^[1-9]\d?$/.test(ga) && +ga <= chapters.length && !/^GA/i.test(words);
  if (wits.has(ga) && !chapter) return `#/ms/${encodeURIComponent(ga)}`;
  if (words && !/^((gospel of )?(john|jhn|joh|jn)\b\.?\s*)?\d+(\D|$)/i.test(words)) return `#/find?q=${encodeURIComponent(words)}`;
  const { c, v } = parseRef(words, chapters);
  return v ? verseHref(c, v) : `#/john/${c}`;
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

const cls = c => [c.n ? "n" : "", c.s ? "hide-s" : ""].join(" ").trim();
/** Sortable table. cols: {h, get, cell, n? number, first? largest first, s? hidden on phones}. */
export function table(el, { cols, rows, q = new URLSearchParams(), limit = 100, caption = "", sort = 0 }) {
  const asked = /^(\d+)(d?)$/.exec(q.get("sort") ?? "");       // "2d": third column, descending
  let key = asked && cols[+asked[1]] ? +asked[1] : sort, all = q.has("all");
  let down = asked && key === +asked[1] ? !!asked[2] : !!cols[key].first;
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
      `<th scope="col" class="${cls(c)}" aria-sort="${i === key ? (down ? "descending" : "ascending") : "none"}"><button type="button" data-i="${i}">${c.h}${i === key ? (down ? " ↓" : " ↑") : ""}</button></th>`).join("")}</tr></thead>
      <tbody>${shown.map(r => `<tr>${cols.map(c => `<td class="${cls(c)}">${c.cell(r)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
      ${rows.length ? "" : `<p class="quiet">Nothing matches.</p>`}
      ${shown.length < sorted.length ? `<p><button class="btn" type="button" data-all>Show all ${sorted.length}</button></p>` : ""}`;
    $$("[data-i]", el).forEach(b => b.onclick = () => {
      const i = +b.dataset.i;
      if (i === key) down = !down; else { key = i; down = !!cols[i].first; }
      setQuery({ sort: key !== sort || down !== !!cols[sort].first ? `${key}${down ? "d" : ""}` : null });
      draw();
      $(`[data-i="${i}"]`, el).focus();
    });
    const more = $("[data-all]", el);
    if (more) more.onclick = () => { all = true; setQuery({ all: 1 }); draw(); };
  };
  draw();
  return { update(r) { rows = r; draw(); } };
}
