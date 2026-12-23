import {
  $, $$, load, esc, num, plural, witnesses, ref, verseHref, step, ranges, rangeText, own, setQuery, whoAreThey, gloss,
} from "./core.js";
import { dateChart } from "./dates.js";

const MEASURES = {
  d: { name: "Between groups", key: "Differences per 100 words between groups", say: v => `${num(v.d)} differences per 100 words between groups` },
  wd: { name: "Within groups", key: "Differences per 100 words within a group", say: v => `${num(v.wd)} differences per 100 words within a group` },
  omit: { name: "Verse left out", key: "Manuscripts that leave the verse out", say: v => v.omit ? `${plural(v.omit, "manuscript")} ${v.omit === 1 ? "leaves" : "leave"} the verse out` : "in every manuscript with text here" },
};

function keyLabels(m, s) {
  const b = m === "omit" ? s.omit_breaks : s.heat_breaks, last = b.length;
  if (m === "omit") return ["none", "1", "2–4", "5–9", "10–19", "20 or more"];
  return [...b.map((x, i) => i ? b[i - 1] ? `over ${b[i - 1]} to ${x}` : `up to ${x}` : "0"), `over ${b[last - 1]}`];
}

function mapHtml(verses, s, m) {
  const rows = s.chapters.map(ch => {
    const cells = verses.filter(v => v.c === ch.c).map(v => {
      const q = step(v[m] ?? 0, m === "omit" ? s.omit_breaks : s.heat_breaks);
      return `<a class="cell q${q}${v.thin && m !== "omit" ? " thin" : ""}" href="${verseHref(v.c, v.v)}" data-id="${v.id}" tabindex="-1" aria-label="${ref(v.c, v.v)}, ${esc(MEASURES[m].say(v))}"></a>`;
    }).join("");
    return `<div class="row"><a href="#/john/${ch.c}" aria-label="Chapter ${ch.c}">${ch.c}</a><div class="cells">${cells}</div></div>`;
  }).join("");
  const labels = keyLabels(m, s).map((l, i) => `<span><i class="q${i}"></i>${l}</span>`).join("");
  const widest = Math.max(...s.chapters.map(c => c.verses));
  const ruler = Array.from({ length: widest }, (_, i) => `<span>${i === 0 || (i + 1) % 5 === 0 ? i + 1 : ""}</span>`).join("");
  return `<div class="panel"><div class="info" id="info">${HINT}</div>
    <div class="key"><b>${MEASURES[m].key}</b>${labels}${m === "omit" ? "" : `<span><i class="q2 thin"></i>little early evidence</span>`}</div></div>
    <div class="row ruler" aria-hidden="true"><span>Verse</span><div class="cells">${ruler}</div></div><div class="map">${rows}</div>`;
}
const HINT = `<span class="quiet">Point at a block, or tap it, to read about the verse.</span>`;

/** What the groups do in a verse, in words. */
function state(v) {
  const parts = [];
  if (v.split) parts.push(`the groups read differently at ${plural(v.split, "place")}`);
  if (v.divided) parts.push(`a group is divided at ${plural(v.divided, "place")}`);
  if (v.edition) parts.push(`all groups differ from the ${v.c === 5 && v.v === 4 ? "collation’s base text" : "printed text"} at ${plural(v.edition, "place")}`);
  const t = parts.join("; ") || "the groups agree on every reading";
  return t[0].toUpperCase() + t.slice(1);
}

function wireMap(verses, m) {
  const by = new Map(verses.map(v => [v.id, v])), info = $("#info"), cells = $$(".cell");
  const show = (el, link) => {
    const v = by.get(el.dataset.id);
    cells.forEach(c => c.classList.toggle("on", c === el));
    info.innerHTML = `${link ? `<a class="btn" href="${verseHref(v.c, v.v)}">Open ${ref(v.c, v.v)}</a>` : ""}<div>${link ? "" : `<b>${ref(v.c, v.v)}</b> · `}${esc(MEASURES[m].say(v))}${m === "d" ? ` <span class="quiet hide-s">(95% interval ${num(v.lo)}–${num(v.hi)})</span>` : ""}</div>
      <div class="quiet">${state(v)}${m !== "omit" && v.omit ? ` · left out by ${plural(v.omit, "manuscript")}` : ""}${v.note ? " · has a note" : ""}${v.thin ? " · little early evidence" : ""}</div>`;
  };
  const map = $(".map");
  let touch = false;
  map.onpointerdown = e => { touch = e.pointerType === "touch"; };
  map.onpointerover = e => { if (e.pointerType === "mouse" && e.target.matches(".cell")) show(e.target); };
  map.addEventListener("focusin", e => { if (e.target.matches(".cell")) show(e.target, touch); });
  map.onclick = e => {                       // first tap explains, the link in the panel opens
    if (touch && e.target.matches(".cell")) { e.preventDefault(); show(e.target, true); }
  };
  cells[0].tabIndex = 0;
  map.onkeydown = e => {
    const i = cells.indexOf(e.target);
    if (i < 0) return;
    const row = e.target.closest(".row"), col = $$(".cell", row).indexOf(e.target);
    const vertical = sib => { const r = $$(".cell", sib); return r[Math.min(col, r.length - 1)]; };
    const to = { ArrowRight: () => cells[i + 1], ArrowLeft: () => cells[i - 1],
      ArrowDown: () => row.nextElementSibling && vertical(row.nextElementSibling),
      ArrowUp: () => row.previousElementSibling && vertical(row.previousElementSibling),
      Home: () => $(".cell", row), End: () => $$(".cell", row).at(-1) }[e.key]?.();
    if (!to) return;
    e.preventDefault();
    e.target.tabIndex = -1; to.tabIndex = 0; to.focus();
  };
}

function chapterChart(s) {
  const max = Math.max(...s.chapters.map(c => c.hi)), x = v => 100 * v / max;
  const g = s.gospel.between, ticks = [0, 2, 4, 6, 8].filter(t => t <= max && Math.abs(t - g) > .6);
  return `<p>How often do two manuscripts from different groups differ? The dot is the chapter’s value, the line around it the 95% interval. The red line marks the whole Gospel.</p>
    <div class="scroll"><table class="bars"><thead><tr><th scope="col">Chapter</th><th scope="col" style="width:55%">Differences per 100 words between groups
      <span class="axis" aria-hidden="true">${ticks.map(t => `<i style="left:${x(t)}%">${t}</i>`).join("")}<b style="left:${x(g)}%">Gospel ${num(g)}</b></span></th><th scope="col" class="n">Value</th><th scope="col" class="n hide-s">Rank (1 = most)</th></tr></thead><tbody>
    ${s.chapters.map(c => `<tr><td><a href="#/john/${c.c}">John ${c.c}</a></td>
      <td><span class="track range" role="img" aria-label="${num(c.d)}, interval ${num(c.lo)} to ${num(c.hi)}" data-tip="${esc(`<b>John ${c.c}</b><div>${num(c.d)} per 100 words</div><div>95% interval ${num(c.lo)}–${num(c.hi)}</div>`)}"><i style="left:${x(c.lo)}%;width:${x(c.hi) - x(c.lo)}%"></i><u style="left:${x(s.gospel.between)}%"></u><b style="left:${x(c.d)}%"></b></span></td>
      <td class="n">${num(c.d)}</td><td class="n hide-s">${c.rank} <span class="quiet">(from ${c.rank_lo} to ${c.rank_hi})</span></td></tr>`).join("")}</tbody></table></div>`;
}

const bar = (x, max) => `<span class="track"><i style="width:${100 * x / max}%"></i></span>`;

export async function overview(q) {
  const [s, verses, wits, notes] = await Promise.all([load("summary.json"), load("verses.json"), witnesses(), load("notes.json")]);
  const m = own(MEASURES, q.get("m")) ? q.get("m") : "d";
  const at = (c, v) => verses.find(x => x.c === c && x.v === v);
  const c = s.corpus, dis = s.changes.dispute;
  const v54 = at(5, 4), pa = at(8, 3), v118 = at(1, 18);
  const top = s.most.map(r => at(r.c, r.v)), max = Math.max(...top.map(v => v.d));
  const gone = ranges(s.omitted.map(r => at(r.c, r.v)), verses).sort((a, b) => b[0].omit - a[0].omit);
  const early = v => v.early_omit ? `, ${v.early_omit} of them copied by ${s.early_until}` : "";
  const chart = dateChart(wits, s), omits = s.omitted.map(r => at(r.c, r.v)).filter(v => v.elsewhere).map(v => v.omit);
  const html = `
  <h1>Where the manuscripts of John disagree</h1>
  <p class="lead-in">${c.manuscripts} Greek manuscripts of John, compared word by word. Scholars sort them into groups whose copies tend to read alike.
    For about ${Math.round(100 * dis.same_share)} of every 100 words, all the main groups have the same text. For about ${Math.round(100 * dis.split_share)} the groups differ from one another, and for ${Math.round(100 * dis.divided_share)} a single group is split.
    Most of these differences are word order, small words or grammar.</p>
  ${whoAreThey()}

  <h2>Three well-known places</h2>
  <div class="cards">
    <a class="card" href="${verseHref(5, 4)}"><span class="ref">John 5:4</span><b>The angel at the pool</b>A verse missing from ${plural(v54.omit, "manuscript")}${early(v54)}. ${v54.text} have it.</a>
    <a class="card" href="${verseHref(7, 53)}"><span class="ref">John 7:53–8:11</span><b>The woman taken in adultery</b>${Math.min(...omits)} to ${Math.max(...omits)} manuscripts lack each verse of the story${early(pa)}. ${pa.text} have it, ${Object.keys(pa.elsewhere).length} of them in another place.</a>
    <a class="card" href="${verseHref(1, 18, "12-12")}"><span class="ref">John 1:18</span><b>“God” or “Son”</b>The oldest copies have “one and only God”, most others “the one and only Son”. In the scribes’ abbreviations the two differ by one letter.</a>
  </div>
  <p><a href="#/places">All the places where the difference matters most</a></p>

  <h2 id="map">Every verse at a glance</h2>
  <p>Each block is a verse, each row a chapter. <span class="if-light">Darker</span><span class="if-dark">Brighter</span> means more disagreement.</p>
  <div class="mapbar"><div class="seg" role="group" aria-label="What the map shows">${Object.entries(MEASURES).map(([k, x]) =>
    `<button type="button" data-m="${k}" aria-pressed="${k === m}">${x.name}</button>`).join("")}</div><button type="button" class="skip-map">Skip the map</button></div>
  <div id="mapbox">${mapHtml(verses, s, m)}</div>

  <h2 id="after-map" tabindex="-1">What the comparison shows</h2>
  <ul class="findings">${s.findings.map(f => `<li>${md(f)}</li>`).join("")}</ul>

  <h2>When the Byzantine text appears</h2>
  ${chart.html}

  <h2>Chapter by chapter</h2>
  ${chapterChart(s)}

  <div class="two"><section><h2>Verses with the most disagreement</h2>
    <p class="small quiet">Word order and small words count too. Verses of fewer than ${s.min_words} words are left out, and so are verses with little early evidence or without a whole group. Intervals overlap, so the exact order is uncertain.</p>
    <table class="bars"><thead><tr><th scope="col">Verse</th><th scope="col" style="width:50%">Differences per 100 words</th><th scope="col" class="n">95% interval</th></tr></thead><tbody>${top.map(v =>
      `<tr><td><a href="${verseHref(v.c, v.v)}">${v.c}:${v.v}</a></td><td>${bar(v.d, max)}</td><td class="n">${num(v.d)} <span class="quiet">(${num(v.lo)}–${num(v.hi)})</span></td></tr>`).join("")}</tbody></table>
    <p><a href="#/verses">All verses</a></p></section>
  <section><h2>Verses some manuscripts leave out</h2>
    <p class="small quiet">First hands only. Copies damaged at the place are not counted.</p>
    <table><thead><tr><th scope="col">Verse</th><th scope="col" class="n">Leave it out</th><th scope="col" class="n">Have it</th><th scope="col" class="n">Early, without it</th></tr></thead><tbody>${gone.map(r => {
      const x = r.reduce((a, b) => b.omit > a.omit ? b : a);
      return `<tr><td><a href="${verseHref(r[0].c, r[0].v)}">${rangeText(r)}</a></td><td class="n">${x.omit}</td><td class="n">${x.text}</td><td class="n">${x.early_omit}</td></tr>`;
    }).join("")}</tbody></table>
    <p class="small quiet">A range shows its highest count. <a href="#/verses?show=omit">All verses some manuscripts leave out</a></p></section></div>

  <h2>Where the printed text stands nearly alone</h2>
  <p>Modern editors weigh manuscripts and do not count them. At these places NA28 prints a reading few of the manuscripts compared here have.</p>
  <div class="scroll"><table><thead><tr><th scope="col">Verse</th><th scope="col">Printed</th><th scope="col" class="n">Copies</th><th scope="col">Most common other reading</th><th scope="col" class="n">Copies</th></tr></thead><tbody>${s.edition.map(e =>
    `<tr><td><a href="${verseHref(e.c, e.v, e.unit)}">${e.c}:${e.v}</a></td><td>${greek(e.base, "no word here")}${gloss(e.g)}</td><td class="n">${e.n_base} of ${e.n}</td><td>${greek(e.top, "left out")}${gloss(e.gt)}</td><td class="n">${e.n_top} of ${e.n}</td></tr>`).join("")}</tbody></table></div>
  <p class="small quiet">At 5:4 the printed words come from the collation’s base text. NA28 leaves the verse out.</p>`;
  return {
    html, ready() {
      wireMap(verses, m);
      chart.ready();
      $(".skip-map").onclick = () => { $("#after-map").focus(); $("#after-map").scrollIntoView(); };
      $$("[data-m]").forEach(b => b.onclick = () => {
        const k = b.dataset.m;
        setQuery({ m: k === "d" ? null : k });
        $$("[data-m]").forEach(x => x.setAttribute("aria-pressed", x === b));
        $("#mapbox").innerHTML = mapHtml(verses, s, k);
        wireMap(verses, k);
      });
    },
  };
}

const greek = (t, none) => t ? `<span class="gk" lang="grc">${esc(t)}</span>` : `<i>${none}</i>`;
/** The findings use **bold** and nothing else. */
export const md = t => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
