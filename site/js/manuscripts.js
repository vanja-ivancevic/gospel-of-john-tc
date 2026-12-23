import {
  $, load, esc, num, plural, witnesses, GROUPS, GROUP_NAME, ABOUT, groupKey, grp, bySiglum, dateText, wit, verseHref, table, siglum, setQuery,
  KIND, typeOf, shortName, fullName, gloss, keeps, KEPT, ord,
} from "./core.js";
import { witnessesOf } from "./text.js";
import { nearest } from "./tip.js";

const WHY = {
  welsby_2014: "Listed as a member of Family 1 by Alison Welsby (A Textual Study of Family 1 in the Gospel of John, 2014).",
  perrin_2018: "Listed as a member of Family 13 by Jac Perrin (Family 13 in Saint John’s Gospel, 2018).",
  igntp_iohannes_apparatus: "Listed as a member of Family 1 in the IGNTP apparatus of the family.",
  manual: "Placed by this project in the early Alexandrian core, which other manuscripts are compared with.",
  computed_profile: "Placed by its readings, as follows.",
  insufficient_text: "Too little text survives to place it.",
};
const FIRM = 90, WEAK = 50;                             // support, in % of rebuilt trees

function tree(t, wits) {
  const at = new Map(t.nodes.map(n => [n.id, n])), leaves = t.nodes.filter(n => n.ga);
  const xs = t.nodes.map(n => n.x), ys = t.nodes.map(n => n.y), pad = 40;
  const [x0, x1, y0, y1] = [Math.min(...xs) - pad, Math.max(...xs) + pad, Math.min(...ys) - pad / 2, Math.max(...ys) + pad / 2];
  // Named and voting manuscripts get their label first; one that would cover a dot or another label stays a dot.
  const rank = n => { const w = wits.get(n.ga); return ["Byz", "mixed", "fragment"].includes(w.group) ? w.name ? 1 : 2 : 0; };
  const dots = leaves.map(n => [n.x - 4, n.y - 4, n.x + 4, n.y + 4, n.id]), boxes = [], label = new Map();
  const hit = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
  for (const n of [...leaves].sort((a, b) => rank(a) - rank(b))) {
    const w = 6 * n.ga.length + 4, side = n.x < at.get(n.parent).x;
    for (const left of [side, !side]) {
      const b = [left ? n.x - 6 - w : n.x + 4, n.y - 5, left ? n.x - 4 : n.x + 6 + w, n.y + 5];
      if (boxes.some(o => hit(b, o)) || dots.some(o => o[4] !== n.id && hit(b, o))) continue;
      boxes.push(b); label.set(n.id, left); break;
    }
  }
  const strength = n => n.support == null ? "" : n.support >= FIRM ? "firm" : n.support < WEAK ? "weak" : "";
  const bar = .1 * t.scale, by = y1 - 24, bx = x0 + 20;
  const svg = `<svg class="tree big" viewBox="${x0} ${y0} ${x1 - x0} ${y1 - y0}" role="img" aria-label="Unrooted tree of ${leaves.length} manuscripts. The table above lists the same manuscripts by group.">
    ${t.nodes.filter(n => n.parent != null).map(n => { const p = at.get(n.parent); return `<line class="${strength(n)}" x1="${p.x}" y1="${p.y}" x2="${n.x}" y2="${n.y}"/>`; }).join("")}
    ${leaves.map(n => { const w = wits.get(n.ga), left = label.get(n.id);
      return `<circle cx="${n.x}" cy="${n.y}" r="3.5" style="fill:var(--g-${w.group});stroke:var(--ink-2);stroke-width:.4"/>${label.has(n.id) ? `<text x="${n.x + (left ? -6 : 6)}" y="${n.y + 3.5}" text-anchor="${left ? "end" : "start"}">${esc(n.ga)}</text>` : ""}`; }).join("")}
    <line class="firm" x1="${bx}" x2="${bx + bar}" y1="${by}" y2="${by}"/><text x="${bx}" y="${by + 14}">10 in 100 contested places differ</text></svg>`;
  const inner = t.nodes.filter(n => n.support != null);
  return { svg, marks: leaves.map(n => ({ x: n.x, y: n.y, href: `#/ms/${n.ga}`, w: wits.get(n.ga) })), inner: inner.length, firm: inner.filter(n => n.support >= FIRM).length, weak: inner.filter(n => n.support < WEAK).length };
}

export async function manuscripts(q) {
  const [s, wits, t] = await Promise.all([load("summary.json"), witnesses(), load("tree.json").catch(() => null)]);
  const all = [...wits.values()], apart = all.filter(w => w.group === "f1" && !w.votes).map(w => w.ga).sort(bySiglum), g0 = GROUPS.includes(q.get("group")) ? q.get("group") : "", drawn = t && tree(t, wits);
  const html = `<h1>Manuscripts</h1>
  <p>The collation covers ${s.corpus.manuscripts} manuscripts: ${s.corpus.papyri} papyri, ${s.corpus.majuscules} majuscules, ${s.corpus.minuscules} minuscules and ${s.corpus.lectionaries} lectionaries. ${s.corpus.supplements} sets of replacement leaves copied later are counted as witnesses of their own (S), making ${s.corpus.witnesses}.</p>
  <div class="cards">${GROUPS.map(g => `<a class="card" href="#/manuscripts?group=${g}"><b>${grp(g)} <span class="quiet small">${s.groups[g]?.n ?? 0}</span></b><span class="small">${ABOUT[g]}</span></a>`).join("")}</div>
  <div class="ctl"><label>Find <input type="text" id="find" placeholder="number, name or library"></label>
    <label>Group <select id="g"><option value="">All</option>${GROUPS.map(g => `<option value="${g}"${g === g0 ? " selected" : ""}>${GROUP_NAME[g]}</option>`).join("")}</select></label><span id="count" role="status" class="quiet"></span></div>
  <p class="small quiet">“Byzantine readings”: how often a copy has the Byzantine reading at the places where the Byzantine and the early Alexandrian text differ.</p>
  <div id="t"></div>
  ${t ? `<h2>Who reads like whom</h2><p>Manuscripts that agree more often sit closer together. The tree is built from the share of contested places where two manuscripts agree. It shows likeness and gives no direction of copying: many of these copies took readings from more than one source, which no tree can draw.</p>
    <p>Thick branches are firm: ${drawn.firm} of the ${drawn.inner} inner branches return in at least ${FIRM} of 100 trees rebuilt from redrawn verses. The ${drawn.weak} pale ones return in fewer than ${WEAK} and may be chance. Point at a dot, or tap it, to see the manuscript.</p>
    ${apart.length ? `<p>${apart.map(g => wit(g)).join(", ")} are listed as a branch of Family 1 but read mostly like Byzantine copies, as the tree shows. They cast no vote for the family.</p>` : ""}
    ${groupKey(GROUPS.filter(g => g !== "fragment"))}<p class="small quiet only-s">Swipe sideways to see the whole tree.</p><div class="scroll">${drawn.svg}</div>
    <p class="small quiet">Data: <a href="downloads/john_witnesses_nj.nwk">Newick</a>, <a href="downloads/john_witnesses.nex">distances (NEXUS)</a>, <a href="downloads/john_witnesses_characters.nex">characters (NEXUS)</a>.</p>` : ""}`;
  return {
    title: "Manuscripts", html, keepScroll: q.has("group"), ready() {
      const pct = w => w.placed ? w.byz / w.diag : null;
      const view = table($("#t"), { rows: [], q, cols: [
        { h: "Number", get: w => w.ga, cmp: bySiglum, cell: w => wit(w.ga) },
        { h: "Name or kind", get: w => w.name ?? `~${typeOf(w.ga)}`, cell: w => w.name ? esc(w.name) : `<span class="quiet">${w.of ? `replacement leaves of ${w.of}` : typeOf(w.ga)}</span>` },
        { h: "Copied", get: w => w.mid, cell: w => dateText(w) },
        { h: "Group", get: w => GROUPS.indexOf(w.group), cell: w => `${grp(w.group)}${w.sub ? ` <span class="quiet">(${esc(w.sub)})</span>` : ""}` },
        { h: "Byzantine readings", n: 1, first: 1, get: pct, cell: w => pct(w) == null ? `<span class="quiet">too little text</span>` : `${Math.round(100 * pct(w))}%` },
        { h: "Verses", n: 1, first: 1, s: 1, get: w => w.verses, cell: w => w.verses },
      ] });
      const draw = () => {
        const f = $("#find").value.trim().toLowerCase(), no = siglum(f), g = $("#g").value;
        const rows = all.filter(w => (!g || w.group === g) && (!f || (/^(aleph|ℵ)$/.test(f) ? w.ga === no : w.ga.startsWith(no)) || `${w.name ?? ""} ${w.kept ?? ""}${w.commentary ? " commentary" : ""}`.toLowerCase().includes(f)));
        rows.sort((a, b) => (b.ga === no) - (a.ga === no));
        view.update(rows); $("#count").textContent = plural(rows.length, "witness", "witnesses");
      };
      $("#find").oninput = draw;
      $("#g").onchange = () => { setQuery({ group: $("#g").value }); draw(); };
      draw();
      const svg = $("svg.tree");
      if (svg) nearest(svg, drawn.marks, d => `<b>${esc(fullName(d.w))}</b><div>${GROUP_NAME[d.w.group]}</div><div>Copied: ${dateText(d.w)}</div>`);
      if (q.has("group")) $("#t").scrollIntoView({ block: "start" });
    },
  };
}

/** Its reading at one place: index into u.r, or -1. */
const readingOf = (v, u, ga) => u.r.findIndex(r => witnessesOf(v, u, r).includes(ga));

/** What the data say about one copy, in sentences. */
function portrait(w, wits, s, verses, known) {
  const own = [...wits.values()].filter(x => !x.of && x.mid != null).sort((a, b) => a.mid - b.mid), out = [];
  const older = own.filter(x => x.late < w.early).length, share = w.verses / s.corpus.verses;
  if (!w.of && w.mid != null && w.mid <= s.early_until) out.push(older < 3 ? "One of the oldest copies compared here." : `One of ${own.filter(x => x.mid <= s.early_until).length} copies here made by about ${s.early_until}.`);
  out.push(share > .95 ? "It has nearly all of John." : share >= .1 ? `It has text in about ${Math.round(100 * share)}% of the verses of John.` : `It has text in ${plural(w.verses, "verse")} of John.`);
  const state = (c, v, name) => {
    const x = known.verse[`${c}:${v}`], at = verses.find(y => y.c === c && y.v === v).elsewhere?.[w.ga];
    if (x.omit?.includes(w.ga)) out.push(`It leaves out <a href="${verseHref(c, v)}">${name}</a>.`);
    else if (x.present.includes(w.ga)) out.push(`It has <a href="${verseHref(c, v)}">${name}</a>${at ? `, placed after ${at}` : ""}.`);
  };
  state(5, 4, "the angel at the pool (5:4)");
  const story = known.story, has = story.filter(x => x.present.includes(w.ga)).length, gone = story.filter(x => x.omit?.includes(w.ga)).length;
  const link = `<a href="${verseHref(7, 53)}">the woman taken in adultery (7:53–8:11)</a>`, where = verses.find(y => y.elsewhere?.[w.ga])?.elsewhere[w.ga];
  if (has) out.push(`It has ${has < story.length ? `${has} of the ${story.length} verses of ` : ""}${link}${where ? `, placed after ${where}` : ""}.`);
  else if (gone) out.push(`It leaves out ${link}${gone < story.length ? `, as far as its text survives` : ""}.`);
  const placed = [...wits.values()].filter(x => x.placed), best = (f, t) => { const n = 1 + placed.filter(x => f(x) > f(w)).length; return w.placed && n <= 3 ? `, ${n === 1 ? "more than in" : `the ${ord(n)} most of`} any ${n === 1 ? "other " : ""}${t}` : ""; };
  if (w.alone) out.push(`${plural(w.alone, "reading")} ${w.alone === 1 ? "stands" : "stand"} in no other copy compared here${best(x => x.alone, "manuscript")}.${w.alone_vid ? ` ${w.alone_vid} of them ${w.alone_vid === 1 ? "is" : "are"} uncertain.` : ""}`);
  if (w.commentary) out.push("The book is a commentary: the Gospel text stands between passages of explanation.");
  if (w.fixed) out.push(`Other hands than the copyist’s changed its Alexandrian reading to the Byzantine one ${plural(w.fixed[0], "time")}, and the other way ${plural(w.fixed[1], "time")}.`);
  return `<ul class="findings">${out.map(x => `<li>${x}</li>`).join("")}</ul>`;
}

export async function manuscript(ga, q) {
  const [s, wits, places, verses, c5, c7, c8] = await Promise.all([load("summary.json"), witnesses(), load("known.json"), load("verses.json"), load("chapters/5.json"), load("chapters/7.json"), load("chapters/8.json")]);
  const known = { verse: { "5:4": c5.verses.find(v => v.v === 4) }, story: [...c7.verses.filter(v => v.v === 53), ...c8.verses.filter(v => v.v <= 11)] };
  const w = wits.get(ga);
  if (!w) return { title: ga, html: `<h1>No manuscript “${esc(ga)}”</h1><p>The collation does not cite it. See the <a href="#/manuscripts">list of manuscripts</a>.</p>` };
  const other = wits.has(q.get("with")) && q.get("with") !== ga ? q.get("with") : "";
  const firstCh = w.ch.findIndex(n => n > 0) + 1;
  const c = +q.get("c") >= 1 && +q.get("c") <= s.chapters.length ? +q.get("c") : firstCh;
  const at = (ch, o = other) => `#/ms/${encodeURIComponent(ga)}?c=${ch}${o ? `&with=${encodeURIComponent(o)}` : ""}`;
  // The chapter on show if both have text there, else the first they share.
  const shared = (ch, o) => { const has = i => w.ch[i] && wits.get(o).ch[i]; return has(ch - 1) ? ch : 1 + Math.max(0, w.ch.findIndex((_, i) => has(i))); };
  let list = "";
  if (c) {
    const data = await load(`chapters/${c}.json`);
    let compared = 0, whole = 0;            // places; verses that one side leaves out
    const rows = [];
    for (const v of data.verses) {
      const out = v.omit?.includes(ga), theyOut = other && v.omit?.includes(other);
      const verseLink = `<a href="${verseHref(c, v.v)}">${c}:${v.v}</a>`;
      if (out && !other) whole++, rows.push(`<tr><td>${verseLink}</td><td colspan="3">leaves the whole verse out</td></tr>`);
      if (other && ((out && v.present.includes(other)) || (theyOut && v.present.includes(ga))))
        whole++, rows.push(`<tr><td>${verseLink}</td><td>${out ? "<i>verse left out</i>" : "has the verse"}</td><td>${theyOut ? "<i>verse left out</i>" : "has the verse"}</td><td></td></tr>`);
      if (!v.present.includes(ga)) continue;
      for (const u of v.units) {
        if (["spelling", "lectionary"].includes(u.kind)) continue;
        const mine = readingOf(v, u, ga);
        if (mine < 0) continue;
        const r = u.r[mine], show = x => keeps(x) ? KEPT : `${x.t ? `<span class="gk" lang="grc">${esc(x.t)}</span>` : `<i>${u.lemma ? "left out" : "no word here"}</i>`}${gloss(x.g)}`;
        if (other) {
          const theirs = readingOf(v, u, other);
          if (theirs < 0) continue;
          if (!(u.over && r.base && u.r[theirs].base)) compared++;   // a stretch counts when one departs from it
          if (theirs === mine || r.note || u.r[theirs].note) continue;
          rows.push(`<tr><td><a href="${verseHref(c, v.v, u.id)}">${c}:${v.v}</a></td><td>${show(r)}</td><td>${show(u.r[theirs])}</td><td>${KIND[u.kind]}</td></tr>`);
        } else {
          if (!(u.over && r.base)) compared++;
          if (r.base || r.note) continue;
          rows.push(`<tr><td><a href="${verseHref(c, v.v, u.id)}">${c}:${v.v}</a></td><td>${show(u.r[0])}</td><td>${show(r)}</td><td class="n">${r.n - 1 || "alone"}</td></tr>`);
        }
      }
    }
    const n = rows.length - whole;
    const places = compared ? `${other ? `${plural(n, "difference")} between ${esc(ga)} and ${esc(other)}` : `${plural(n, "place")} where ${esc(ga)} differs from the printed text`} in John ${c}, of ${compared} places with variation where ${other ? "both have" : "it has"} text. Spelling is left out.` : "";
    const verses = whole ? (other ? `One of them leaves out ${plural(whole, "whole verse")} that the other has.` : `${esc(ga)} leaves out ${plural(whole, "whole verse")} of John ${c}.`) : "";
    list = other && !compared && !whole ? `<p>${esc(ga)} and ${esc(other)} share no text in John ${c}.</p>` : w.ch[c - 1] || rows.length ? `<p>${places} ${verses}</p>
      <div class="scroll"><table><thead><tr><th scope="col">Verse</th><th scope="col">${other ? esc(ga) : "Printed text"}</th><th scope="col">${other ? esc(other) : esc(ga)}</th><th scope="col"${other ? "" : ' class="n"'}>${other ? "Kind of place" : "Others with it"}</th></tr></thead><tbody>${rows.join("")}</tbody></table></div>` : `<p>${esc(ga)} has no text in John ${c}.</p>`;
  }
  const at27 = places.map(p => [p, p.r.find(r => r.w.includes(ga))]).filter(([, r]) => r), rest = w.diag - w.byz - w.alx, d = w.dated;
  const html = `<div class="crumb"><a href="#/manuscripts">Manuscripts</a></div>
  <h1>${esc(ga)}${w.name ? ` <span class="quiet sub">${esc(w.name)}</span>` : ` <span class="quiet sub">${w.of ? "Replacement leaves" : typeOf(ga)}</span>`}</h1>
  <div class="facts">
    <div><b>${dateText(w)}</b><span>${w.early == null ? "the sources used give no date" : d ? `date of copying${{ colophon: ", from a scribe’s note", palaeography: ", from the handwriting" }[d.basis] ?? ""}` : "date of copying in the INTF list of manuscripts"}</span></div>
    <div><b>${w.verses}</b><span>verses with some text, of ${s.corpus.verses}</span></div>
    <div><b>${grp(w.group)}</b><span>${w.sub ? `subgroup ${esc(w.sub)}; ` : ""}${w.votes ? "counted in group comparisons" : "not counted in group comparisons"}</span></div>
  </div>
  ${d ? `<p class="small quiet">Date: <a href="${esc(d.url)}">${esc(d.source.replace(/\.$/, ""))}</a>.${d.others ? ` Other opinions: ${esc(d.others.replace(/\.$/, ""))}.` : ""}</p>` : ""}
  ${w.note ? `<p>${esc(w.note.text)} <span class="quiet">(${esc(w.note.source)})</span></p>` : ""}
  ${w.kept ? `<p class="small quiet">Kept in ${esc(w.kept)} (after the IGNTP transcription).</p>` : ""}
  ${w.of ? `<p>Replacement leaves in <a href="#/ms/${w.of}">${esc(w.of)}</a>, copied later than the rest of the book.</p>` : ""}
  <h2>In short</h2>
  ${portrait(w, wits, s, verses, known)}
  <p>${WHY[w.source] ?? ""} ${w.placed ? `At ${w.diag} places where the Byzantine and the early Alexandrian text differ, it has the Byzantine reading ${plural(w.byz, "time")}, the Alexandrian one ${plural(w.alx, "time")}${rest ? ` and another ${plural(rest, "time")}` : ""}.` : w.diag ? `It has text at ${w.diag} of the places that tell the groups apart; ${s.min_diag} are needed.` : ""}</p>
  <p>${[w.url && `<a href="${w.url}">Full transcription at IGNTP</a>`, w.file && `<a href="https://github.com/vanja-ivancevic/gospel-of-john-tc/blob/main/data/raw/IGNTP_greek_john_transcriptions/04_${encodeURIComponent(ga)}.xml">copy of the transcription in this repository (XML)</a>`, w.doc && `<a href="https://ntvmr.uni-muenster.de/manuscript-workspace?docID=${w.doc}">INTF Virtual Manuscript Room</a> (images where available)`].filter(Boolean).join(" · ")}</p>
  ${at27.length ? `<h2>At the well-known places</h2><details${at27.length < 9 ? " open" : ""}><summary>Its reading at ${at27.length} of ${places.length} places</summary><div class="scroll"><table><thead><tr><th scope="col">Verse</th><th scope="col">Question</th><th scope="col">Reading of ${esc(ga)}</th></tr></thead><tbody>${at27.map(([p, r]) =>
    `<tr><td><a href="${verseHref(p.c, p.v, p.u)}">${p.c}:${p.v}</a></td><td>${esc(p.title)}</td><td>${r.vid?.includes(ga) ? `<span class="quiet">(probable)</span> ` : ""}${r.whole ? KEPT : r.t ? `<span class="gk" lang="grc">${esc(r.t)}</span>` : `<i>${p.r[0].t ? "left out" : "no word here"}</i>`}${gloss(r.g)}</td></tr>`).join("")}</tbody></table></div>${at27.length < places.length ? `<p class="small quiet">At the others it leaves the verse out, or its text is lost, damaged or divided between lessons.</p>` : ""}</details>` : ""}
  ${w.near.length ? `<h2>Closest manuscripts</h2><div class="scroll"><table class="bars"><thead><tr><th scope="col">Manuscript</th><th scope="col" class="hide-s">Group</th><th scope="col" class="hide-s">Copied</th><th scope="col" style="width:30%">Agreement
      <span class="axis" aria-hidden="true">${[40, 60, 80, 100].map(x => `<i style="left:${(x - 40) / .6}%">${x}%</i>`).join("")}</span></th><th scope="col" class="n">Value</th><th scope="col" class="n">Places</th><th scope="col"></th></tr></thead><tbody>${w.near.map(x => {
    const o = wits.get(x.ga), X = p => Math.max(0, (100 * p - 40) / .6);
    return `<tr><td>${wit(x.ga)}${o.name ? ` <span class="quiet hide-s">${esc(shortName(o))}</span>` : ""}</td><td class="hide-s">${grp(o.group)}</td><td class="hide-s">${dateText(o)}</td><td><span class="track range" role="img" aria-label="${num(100 * x.agree, 0)}%, interval ${num(100 * x.lo, 0)} to ${num(100 * x.hi, 0)}" data-tip="${esc(`<b>${esc(fullName(o))}</b><div>Agrees at ${num(100 * x.agree, 0)}% of ${x.shared} places</div><div>95% interval ${num(100 * x.lo, 0)}–${num(100 * x.hi, 0)}%</div>`)}"><i style="left:${X(x.lo)}%;width:${X(x.hi) - X(x.lo)}%"></i><b style="left:${X(x.agree)}%"></b></span></td><td class="n">${num(100 * x.agree, 0)}%</td><td class="n">${x.shared}</td><td><a href="${at(shared(c, x.ga), x.ga)}">compare</a></td></tr>`; }).join("")}</tbody></table></div>
    <p class="small quiet">Agreement at contested places: those with at least ${s.contested.manuscripts} manuscripts where the commonest reading has less than ${Math.round(100 * s.contested.most)}% of them. The line is a 95% interval, and the list is ordered by its lower end, so that a fragment with few places does not lead by chance. The median for any two manuscripts is ${num(100 * s.median_agreement, 0)}%.</p>` : ""}
  ${w.hands?.length ? `<h2>Corrections in this copy</h2><div class="scroll"><table><thead><tr><th scope="col">Hand</th><th scope="col">Date</th><th scope="col" class="n">Changes</th><th scope="col" class="n">To the Byzantine reading</th><th scope="col" class="n">To the Alexandrian</th></tr></thead><tbody>${w.hands.map(h =>
    `<tr><td>${h.own ? `the copyist <span class="quiet">(${esc(h.hand)})</span>` : h.hand === "C" && ga !== "05" ? `a corrector <span class="quiet">(C)</span>` : h.hand === "secunda" ? "a second hand" : `corrector ${esc(h.hand)}`}</td><td>${h.when ? esc(h.when) : h.own ? "" : `<span class="quiet">undated</span>`}</td><td class="n">${h.n}</td><td class="n">${h.byz}</td><td class="n">${h.alx}</td></tr>`).join("")}</tbody></table></div>
    <p class="small quiet">Changes: places where the correction gives another reading, spelling aside. The last two columns count exchanges between the leading Alexandrian and the leading Byzantine reading. <a href="#/method?s=numbers">Dates of the hands</a></p>` : ""}
  <h2 id="readings">${other ? `Compared with ${esc(other)}` : "Its own readings"}</h2>
  <div class="ctl"><label>Compare with <input type="text" id="with" list="all" value="${esc(other)}" placeholder="e.g. 03"></label><datalist id="all">${[...wits.keys()].sort(bySiglum).map(g => `<option value="${g}">`).join("")}</datalist>
    ${other ? `<a href="${at(c, "")}">Back to the printed text</a>` : ""}<span id="bad" role="alert"></span></div>
  <nav class="strip" aria-label="Chapter">${w.ch.map((n, i) => `<a href="${at(i + 1)}" class="${n ? "" : "none"}"${i + 1 === c ? ' aria-current="true"' : ""} title="${plural(n, "verse")}">${i + 1}</a>`).join("")}</nav>
  ${w.pages?.[c - 1] ? `<p class="small quiet">Its text of John ${c} begins on ${w.pages[c - 1]}, as numbered in the transcription${w.doc ? `. The page can be looked up in the <a href="https://ntvmr.uni-muenster.de/manuscript-workspace?docID=${w.doc}">INTF Virtual Manuscript Room</a>` : ""}.</p>` : ""}
  ${list}`;
  return {
    title: other ? `${ga} compared with ${other}, John ${c}` : fullName(w), html, keepScroll: q.has("c"), keepFocus: q.has("c"), ready() {
      $("#with").onchange = e => {
        const g = siglum(e.target.value);
        if (!g) location.hash = at(c, "");
        else if (wits.has(g) && g !== ga) location.hash = at(c, g);
        else $("#bad").textContent = `No other manuscript “${g}”.`;
      };
      if (q.has("c")) $("#readings").scrollIntoView({ block: "start" });
    },
  };
}
