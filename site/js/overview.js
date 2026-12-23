import {
  $, $$, load, esc, num, plural, witnesses, GROUPS, groupKey, ref, verseHref, step, ranges,
  rangeText, dateText, own, setQuery,
} from "./core.js";

const MEASURES = {
  d: { name: "Between groups", say: v => `${num(v.d)} places per 100 words where two manuscripts from different groups differ` },
  wd: { name: "Within groups", say: v => `${num(v.wd)} places per 100 words where two manuscripts of one group differ` },
  omit: { name: "Verse left out", say: v => v.omit ? `${plural(v.omit, "manuscript")} ${v.omit === 1 ? "leaves" : "leave"} the verse out` : "in every manuscript with text here" },
};

function keyLabels(m, s) {
  const b = m === "omit" ? s.omit_breaks : s.heat_breaks, last = b.length;
  if (m === "omit") return ["none", "1", "2–4", "5–9", "10–19", "20 or more"];
  return [...b.map((x, i) => i ? `${b[i - 1] || "over 0"}–${x}` : "0"), `over ${b[last - 1]}`];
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
  return `<div class="key" aria-hidden="true">${labels}${m === "omit" ? "" : `<span><i class="q2 thin"></i>little early evidence</span>`}</div>
    <div class="info" id="info">${HINT}</div><div class="map">${rows}</div>`;
}
const HINT = `<span class="quiet">Each block is a verse, each row a chapter. Point at one, or tap it, to read what happens there.</span>`;

/** What the groups do in a verse, in words. */
function state(v) {
  const parts = [];
  if (v.split) parts.push(`the groups read differently at ${plural(v.split, "place")}`);
  if (v.divided) parts.push(`a group is divided at ${plural(v.divided, "place")}`);
  if (v.edition) parts.push(`all groups differ from the printed text at ${plural(v.edition, "place")}`);
  const t = parts.join("; ") || "the groups agree on every reading";
  return t[0].toUpperCase() + t.slice(1);
}

function wireMap(verses, m) {
  const by = new Map(verses.map(v => [v.id, v])), info = $("#info"), cells = $$(".cell");
  const show = (el, link) => {
    const v = by.get(el.dataset.id);
    cells.forEach(c => c.classList.toggle("on", c === el));
    info.innerHTML = `<div><b>${ref(v.c, v.v)}</b> · ${esc(MEASURES[m].say(v))}${v.thin ? ` · <span class="quiet">little evidence: ${esc(v.thin)}</span>` : ""}${link ? ` · <a href="${verseHref(v.c, v.v)}">Open the verse</a>` : ""}</div>
      <div class="quiet">${state(v)}${m !== "omit" && v.omit ? ` · left out by ${plural(v.omit, "manuscript")}` : ""}${v.note ? " · has a note" : ""}</div>`;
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
  return `<div class="scroll"><table><caption>Places per 100 words where two manuscripts from different groups differ. The bar is a 95% interval; the upright line marks the whole Gospel (${num(s.gospel.between)}).</caption>
    <thead><tr><th scope="col">Chapter</th><th scope="col" style="width:55%">Disagreement</th><th scope="col" class="n">Value</th><th scope="col" class="n hide-s">Rank, with interval</th></tr></thead><tbody>
    ${s.chapters.map(c => `<tr><td><a href="#/john/${c.c}">John ${c.c}</a></td>
      <td><span class="track range" role="img" aria-label="${num(c.d)}, interval ${num(c.lo)} to ${num(c.hi)}"><i style="left:${x(c.lo)}%;width:${x(c.hi) - x(c.lo)}%"></i><u style="left:${x(s.gospel.between)}%"></u><b style="left:${x(c.d)}%"></b></span></td>
      <td class="n">${num(c.d)}</td><td class="n hide-s">${c.rank} <span class="quiet">(${c.rank_lo}–${c.rank_hi})</span></td></tr>`).join("")}</tbody></table></div>`;
}

/** Each dated manuscript: when it was copied, how often it has the Byzantine reading. */
function timeChart(wits, s) {
  const pts = [...wits.values()].filter(w => w.mid != null && w.placed).map(w => ({ ...w, y: w.byz / w.diag }));
  const unplaced = [...wits.values()].filter(w => w.mid != null && !w.placed && w.mid < 900).length;
  const W = 760, H = 350, L = 46, R = 12, T = 14, B = 52, x0 = 150, x1 = 1650;
  const X = d => L + (W - L - R) * (d - x0) / (x1 - x0), Y = y => T + (H - T - B) * (1 - y);
  const label = new Set(["01", "02", "03", "05", "P66", "P75", "032", "019", "33", "1582", "038"]);
  const count = c => pts.filter(p => Math.floor(p.mid / 100) === c - 1).length;
  const early = pts.filter(p => p.mid < 700).length, a = wits.get("02");
  return `<div class="scroll"><svg viewBox="0 0 ${W} ${H}" class="tree chart" role="img" aria-label="Scatter plot of ${pts.length} manuscripts: date of copying against share of Byzantine readings. The manuscripts page lists the same figures.">
    ${[0, .25, .5, .75, 1].map(y => `<line x1="${L}" x2="${W - R}" y1="${Y(y)}" y2="${Y(y)}" style="stroke:var(--rule)"/><text x="${L - 6}" y="${Y(y) + 4}" text-anchor="end">${100 * y}%</text>`).join("")}
    ${Array.from({ length: 14 }, (_, i) => i + 3).map(c => `<text x="${X(c * 100 - 50)}" y="${H - 28}" text-anchor="middle">${c === 3 ? "3rd" : `${c}th`}</text><text x="${X(c * 100 - 50)}" y="${H - 12}" text-anchor="middle" class="faint">${count(c)}</text>`).join("")}
    ${pts.map(p => `<a href="#/ms/${p.ga}" tabindex="-1"><circle cx="${X(p.mid)}" cy="${Y(p.y)}" r="4.5" style="fill:var(--g-${p.group});stroke:var(--raised)"><title>${esc(p.name ? `${p.ga}, ${p.name}` : p.ga)}: ${dateText(p)}, Byzantine side at ${p.byz} of ${p.diag} places</title></circle></a>`).join("")}
    ${pts.filter(p => label.has(p.ga)).map(p => `<text class="halo" x="${X(p.mid) + 7}" y="${Y(p.y) + 4}">${p.ga}</text>`).join("")}
  </svg></div>${groupKey(GROUPS.filter(g => pts.some(p => p.group === g)))}
  <p class="small quiet">Each dot is a manuscript, placed by the century it was copied (with the number of dots below) and by how often it has the Byzantine reading where the Byzantine and the early Alexandrian text differ. Both sides are defined by groups of these copies, so the groups sit high and low by construction.</p>
  <p class="small quiet">Only ${early} of the dots are earlier than 700; ${unplaced} more copies made before 900 have too little text to place. Codex Alexandrinus (02), of the ${dateText(a).replace(" century", "")} century, already has the Byzantine reading at ${Math.round(100 * a.byz / a.diag)}% of these places. For the later centuries the editors left out most ordinary Byzantine copies, so those centuries look more varied here than they were.</p>`;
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
  const html = `
  <h1>Where the manuscripts of John disagree</h1>
  <p>${c.manuscripts} Greek manuscripts, compared word by word. For about ${Math.round(100 * dis.same_share)} of every 100 words
    the main groups of manuscripts all have the same leading reading. At ${Math.round(100 * dis.split_share)} the groups lead with different
    readings, and at ${Math.round(100 * dis.divided_share)} a group is itself divided. Many of these differences are small: at about ${Math.round(100 * dis.wording_share)} in 100 the groups
    differ by more than word order, small words or the form of a word.</p>
  <div class="mapbar"><div class="seg" role="group" aria-label="What the map shows">${Object.entries(MEASURES).map(([k, x]) =>
    `<button type="button" data-m="${k}" aria-pressed="${k === m}">${x.name}</button>`).join("")}</div></div>
  <div id="mapbox">${mapHtml(verses, s, m)}</div>

  <h2>Start here</h2>
  <div class="cards">
    <a class="card" href="${verseHref(5, 4)}"><span class="ref">John 5:4</span><b>The angel at the pool</b>${plural(v54.omit, "manuscript")} leave the verse out${early(v54)}. ${v54.text} have it.</a>
    <a class="card" href="${verseHref(7, 53)}"><span class="ref">John 7:53–8:11</span><b>The woman taken in adultery</b>At 8:3, ${plural(pa.omit, "manuscript")} pass over the story${early(pa)}. ${pa.text} have it, ${Object.keys(pa.elsewhere).length} of them in another place.</a>
    <a class="card" href="${verseHref(1, 18, "12-12")}"><span class="ref">John 1:18</span><b>“God” or “Son”</b>The verse has ${plural(v118.places, "place")} of variation. At one of them the oldest copies have “only-begotten God” and most others “the only-begotten Son”. In the scribes’ abbreviations the two differ by one letter.</a>
  </div>
  <details><summary>More well-known places</summary><ul>${notes.notes.filter(n => n.units.length).map(n => {
    const [ch, vs] = n.verse.split(":");
    return `<li><a href="${verseHref(ch, vs, n.units[0].split("/")[1])}">John ${n.verse}</a> ${esc(n.title)}</li>`;
  }).join("")}</ul><p class="small quiet">An editorial selection. ${esc(notes.about)}</p></details>

  <h2>What the comparison shows</h2>
  <ul class="findings">${s.findings.map(f => `<li>${md(f)}</li>`).join("")}</ul>

  <h2>When the Byzantine text appears</h2>
  ${timeChart(wits, s)}

  <h2>Chapter by chapter</h2>
  ${chapterChart(s)}

  <div class="two"><section><h2>Verses with the most disagreement</h2>
    <p class="small quiet">Word order and small words count too. Verses of fewer than ${s.min_words} words are left out, and so are verses with little early evidence or without a whole group.</p>
    <table><thead><tr><th scope="col">Verse</th><th scope="col" style="width:50%">Per 100 words</th><th scope="col" class="n">Value</th></tr></thead><tbody>${top.map(v =>
      `<tr><td><a href="${verseHref(v.c, v.v)}">${v.c}:${v.v}</a></td><td>${bar(v.d, max)}</td><td class="n">${num(v.d)}</td></tr>`).join("")}</tbody></table>
    <p><a href="#/verses">All verses</a></p></section>
  <section><h2>Verses some manuscripts leave out</h2>
    <p class="small quiet">First hands only. Copies damaged at the place are not counted.</p>
    <table><thead><tr><th scope="col">Verse</th><th scope="col" class="n">Leave it out</th><th scope="col" class="n">Have it</th><th scope="col" class="n">Early, without it</th></tr></thead><tbody>${gone.map(r => {
      const x = r.reduce((a, b) => b.omit > a.omit ? b : a);
      return `<tr><td><a href="${verseHref(r[0].c, r[0].v)}">${rangeText(r)}</a></td><td class="n">${x.omit}</td><td class="n">${x.text}</td><td class="n">${x.early_omit}</td></tr>`;
    }).join("")}</tbody></table>
    <p class="small quiet">A range shows its highest count.</p></section></div>

  <h2>Where the printed text stands nearly alone</h2>
  <p>Modern editors weigh manuscripts and do not count them. At these places NA28 prints a reading few of the manuscripts compared here have.</p>
  <div class="scroll"><table><thead><tr><th scope="col">Verse</th><th scope="col">Printed</th><th scope="col" class="n">Copies</th><th scope="col">Most common other reading</th><th scope="col" class="n">Copies</th></tr></thead><tbody>${s.edition.map(e =>
    `<tr><td><a href="${verseHref(e.c, e.v, e.unit)}">${e.c}:${e.v}</a></td><td class="gk" lang="grc">${esc(e.base) || "<i>nothing</i>"}</td><td class="n">${e.n_base}</td><td class="gk" lang="grc">${esc(e.top) || "<i>left out</i>"}</td><td class="n">${e.n_top}</td></tr>`).join("")}</tbody></table></div>
  <p class="small quiet">At 5:4 the printed words come from the collation’s base text. NA28 leaves the verse out.</p>`;
  return {
    html, ready() {
      wireMap(verses, m);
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

/** The findings use **bold** and nothing else. */
export const md = t => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
