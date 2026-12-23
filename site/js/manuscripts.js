import {
  $, $$, load, esc, num, plural, witnesses, GROUPS, GROUP_NAME, groupKey, bySiglum, dateText, wit, verseHref, table, siglum, setQuery,
  KIND,
} from "./core.js";
import { witnessesOf } from "./text.js";

const WHY = {
  welsby_2014: "Listed as a member of Family 1 by Alison Welsby (A Textual Study of Family 1 in the Gospel of John, 2014).",
  perrin_2018: "Listed as a member of Family 13 by Jac Perrin (Family 13 in Saint John’s Gospel, 2018).",
  igntp_iohannes_apparatus: "Listed as a member of Family 1 in the IGNTP apparatus of the family.",
  manual: "Placed by this project in the early Alexandrian core, which other manuscripts are compared with.",
  computed_profile: "Placed by its readings, as follows.",
  insufficient_text: "Too little text survives to place it.",
};
const ABOUT = {
  Alexandrian: "The oldest substantial copies and those that read like them.",
  f1: "Copies descended from one lost ancestor, named after minuscule 1.",
  f13: "Copies descended from another, named after minuscule 13.",
  Byz: "Copies that have the Byzantine reading at four of every five places where it differs from the early Alexandrian copies.",
  mixed: "Copies that side with neither often enough. They count among all manuscripts and cast no group vote.",
  fragment: "Papyri, damaged codices, replacement leaves and lectionaries with too few of those places to tell.",
};

function tree(t, wits) {
  const at = new Map(t.nodes.map(n => [n.id, n])), leaves = t.nodes.filter(n => n.ga);
  const xs = t.nodes.map(n => n.x), ys = t.nodes.map(n => n.y), pad = 40;
  const [x0, x1, y0, y1] = [Math.min(...xs) - pad, Math.max(...xs) + pad, Math.min(...ys) - pad / 2, Math.max(...ys) + pad / 2];
  // Named and voting manuscripts get their label first; one that would cover another stays a dot.
  const rank = n => { const w = wits.get(n.ga); return (w.name ? 0 : 2) + (["Byz", "mixed"].includes(w.group) ? 1 : 0); };
  const boxes = [], label = new Map();
  for (const n of [...leaves].sort((a, b) => rank(a) - rank(b))) {
    const left = n.x < at.get(n.parent).x, w = 6 * n.ga.length + 4;
    const b = [left ? n.x - 6 - w : n.x + 4, n.y - 5, left ? n.x - 4 : n.x + 6 + w, n.y + 5];
    if (boxes.some(o => b[0] < o[2] && o[0] < b[2] && b[1] < o[3] && o[1] < b[3])) continue;
    boxes.push(b); label.set(n.id, left);
  }
  return `<svg class="tree chart" viewBox="${x0} ${y0} ${x1 - x0} ${y1 - y0}" role="img" aria-label="Unrooted tree of ${leaves.length} manuscripts. The table above lists the same manuscripts by group.">
    ${t.nodes.filter(n => n.parent != null).map(n => { const p = at.get(n.parent); return `<line x1="${p.x}" y1="${p.y}" x2="${n.x}" y2="${n.y}"/>`; }).join("")}
    ${leaves.map(n => { const w = wits.get(n.ga), left = label.get(n.id);
      return `<a href="#/ms/${n.ga}" tabindex="-1"><circle cx="${n.x}" cy="${n.y}" r="3.5" style="fill:var(--g-${w.group});stroke:var(--ink-2);stroke-width:.4"><title>${esc(n.ga)}${w.name ? `, ${esc(w.name)}` : ""}: ${GROUP_NAME[w.group]}, ${dateText(w)}</title></circle>${label.has(n.id) ? `<text x="${n.x + (left ? -6 : 6)}" y="${n.y + 3.5}" text-anchor="${left ? "end" : "start"}">${esc(n.ga)}</text>` : ""}</a>`; }).join("")}</svg>`;
}

export async function manuscripts(q) {
  const [s, wits, t] = await Promise.all([load("summary.json"), witnesses(), load("tree.json").catch(() => null)]);
  const all = [...wits.values()], apart = all.filter(w => w.group === "f1" && !w.votes).map(w => w.ga).sort(bySiglum), g0 = GROUPS.includes(q.get("group")) ? q.get("group") : "";
  const html = `<h1>Manuscripts</h1>
  <p>The collation covers ${s.corpus.manuscripts} manuscripts: ${s.corpus.papyri} papyri, ${s.corpus.majuscules} majuscules, ${s.corpus.minuscules} minuscules and ${s.corpus.lectionaries} lectionaries. ${s.corpus.supplements} sets of replacement leaves copied later are counted as witnesses of their own (S), making ${s.corpus.witnesses}.</p>
  <div class="cards">${GROUPS.map(g => `<a class="card" href="#/manuscripts?group=${g}"><b><span class="groups" style="display:inline"><i class="g-${g}"></i></span>${GROUP_NAME[g]} <span class="quiet small">${s.groups[g]?.n ?? 0}</span></b><span class="small">${ABOUT[g]}</span></a>`).join("")}</div>
  <div class="ctl"><label>Find <input type="text" id="find" placeholder="number or name"></label>
    <label>Group <select id="g"><option value="">All</option>${GROUPS.map(g => `<option value="${g}"${g === g0 ? " selected" : ""}>${GROUP_NAME[g]}</option>`).join("")}</select></label><span id="count" role="status" class="quiet"></span></div>
  <div id="t"></div>
  ${t ? `<h2>Who reads like whom</h2><p>Manuscripts that agree more often sit closer together. The tree is built from the share of contested places where two manuscripts agree. It shows likeness and gives no direction of copying: many of these copies took readings from more than one source, which no tree can draw. Labels that would overlap are left out; point at a dot to see its number.</p>
    ${apart.length ? `<p>${apart.map(g => wit(g)).join(", ")} are listed as a branch of Family 1 but read mostly like Byzantine copies, as the tree shows. They cast no vote for the family.</p>` : ""}
    <div class="scroll">${tree(t, wits)}</div>${groupKey(GROUPS.filter(g => g !== "fragment"))}
    <p class="small quiet">Data: <a href="downloads/john_witnesses_nj.nwk">Newick</a>, <a href="downloads/john_witnesses.nex">distances (NEXUS)</a>, <a href="downloads/john_witnesses_characters.nex">characters (NEXUS)</a>.</p>` : ""}`;
  return {
    title: "Manuscripts", html, keepScroll: q.has("group"), ready() {
      const pct = w => w.placed ? w.byz / w.diag : null;
      const view = table($("#t"), { rows: [], q, cols: [
        { h: "Number", get: w => w.ga, cmp: bySiglum, cell: w => wit(w.ga) },
        { h: "Name", get: w => w.name, cell: w => esc(w.name ?? (w.of ? `replacement leaves of ${w.of}` : "")) },
        { h: "Copied", get: w => w.mid, cell: w => dateText(w) },
        { h: "Group", get: w => GROUPS.indexOf(w.group), cell: w => `${GROUP_NAME[w.group]}${w.sub ? ` <span class="quiet">(${esc(w.sub)})</span>` : ""}` },
        { h: "Byzantine side", n: 1, first: 1, get: pct, cell: w => pct(w) == null ? "" : `${Math.round(100 * pct(w))}%` },
        { h: "Verses", n: 1, first: 1, get: w => w.verses, cell: w => w.verses },
      ] });
      const draw = () => {
        const f = $("#find").value.trim().toLowerCase(), no = siglum(f), g = $("#g").value;
        const rows = all.filter(w => (!g || w.group === g) && (!f || (/^(aleph|ℵ)$/.test(f) ? w.ga === no : w.ga.startsWith(no)) || (w.name ?? "").toLowerCase().includes(f)));
        rows.sort((a, b) => (b.ga === no) - (a.ga === no));
        view.update(rows); $("#count").textContent = plural(rows.length, "witness", "witnesses");
      };
      $("#find").oninput = draw;
      $("#g").onchange = () => { setQuery({ group: $("#g").value }); draw(); };
      draw();
      if (q.has("group")) $("#t").scrollIntoView({ block: "start" });
    },
  };
}

/** Its reading at one place: index into u.r, or -1. */
const readingOf = (v, u, ga) => u.r.findIndex(r => witnessesOf(v, u, r).includes(ga));

export async function manuscript(ga, q) {
  const [s, wits] = await Promise.all([load("summary.json"), witnesses()]);
  const w = wits.get(ga);
  if (!w) return { title: ga, html: `<h1>No manuscript “${esc(ga)}”</h1><p>The collation does not cite it. See the <a href="#/manuscripts">list of manuscripts</a>.</p>` };
  const other = wits.has(q.get("with")) && q.get("with") !== ga ? q.get("with") : "";
  const firstCh = w.ch.findIndex(n => n > 0) + 1;
  const c = +q.get("c") >= 1 && +q.get("c") <= s.chapters.length ? +q.get("c") : firstCh;
  const at = (ch, o = other) => `#/ms/${encodeURIComponent(ga)}?c=${ch}${o ? `&with=${encodeURIComponent(o)}` : ""}`;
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
        const r = u.r[mine], show = (x, base) => x ? `<span class="gk" lang="grc">${esc(x)}</span>` : `<i>${base && !u.lemma ? "nothing" : "left out"}</i>`;
        if (other) {
          const theirs = readingOf(v, u, other);
          if (theirs < 0) continue;
          if (!(u.over && r.base && u.r[theirs].base)) compared++;   // a stretch counts when one departs from it
          if (theirs === mine || r.note || u.r[theirs].note) continue;
          rows.push(`<tr><td><a href="${verseHref(c, v.v, u.id)}">${c}:${v.v}</a></td><td>${show(r.t, r.base)}</td><td>${show(u.r[theirs].t, u.r[theirs].base)}</td><td>${KIND[u.kind]}</td></tr>`);
        } else {
          if (!(u.over && r.base)) compared++;
          if (r.base || r.note) continue;
          rows.push(`<tr><td><a href="${verseHref(c, v.v, u.id)}">${c}:${v.v}</a></td><td>${show(u.lemma, true)}</td><td>${show(r.t)}</td><td class="n">${r.n - 1 || "alone"}</td></tr>`);
        }
      }
    }
    const n = rows.length - whole;
    const places = compared ? `${other ? `${plural(n, "difference")} between ${esc(ga)} and ${esc(other)}` : `${plural(n, "place")} where ${esc(ga)} differs from the printed text`} in John ${c}, of ${compared} places with variation where ${other ? "both have" : "it has"} text. Spelling is left out.` : "";
    const verses = whole ? (other ? `One of them leaves out ${plural(whole, "whole verse")} that the other has.` : `${esc(ga)} leaves out ${plural(whole, "whole verse")} of John ${c}.`) : "";
    list = w.ch[c - 1] || rows.length ? `<p>${places} ${verses}</p>
      <div class="scroll"><table><thead><tr><th scope="col">Verse</th><th scope="col">${other ? esc(ga) : "Printed text"}</th><th scope="col">${other ? esc(other) : esc(ga)}</th><th scope="col"${other ? "" : ' class="n"'}>${other ? "Kind of place" : "Others with it"}</th></tr></thead><tbody>${rows.join("")}</tbody></table></div>` : `<p>${esc(ga)} has no text in John ${c}.</p>`;
  }
  const html = `<div class="crumb"><a href="#/manuscripts">Manuscripts</a></div>
  <h1>${esc(ga)}${w.name ? `<br><span class="quiet" style="font-size:.6em">${esc(w.name)}</span>` : ""}</h1>
  <div class="facts">
    <div><b>${dateText(w)}</b>${w.early == null ? "the sources used give no date" : "date of copying, from the handwriting or a scribe’s note"}</div>
    <div><b>${w.verses}</b>verses with some text, of ${s.corpus.verses}</div>
    <div><b><span class="groups" style="display:inline"><i class="g-${w.group}"></i></span>${GROUP_NAME[w.group]}</b>${w.sub ? `subgroup ${esc(w.sub)}; ` : ""}${w.votes ? "counted in group comparisons" : "not counted in group comparisons"}</div>
  </div>
  ${w.of ? `<p>Replacement leaves in <a href="#/ms/${w.of}">${esc(w.of)}</a>, copied later than the rest of the book.</p>` : ""}
  <p>${WHY[w.source] ?? ""} ${w.placed ? `At ${w.diag} places where the Byzantine and the early Alexandrian text differ, it has the Byzantine reading ${w.byz} times and the Alexandrian one ${w.alx} times.` : w.diag ? `It has text at ${w.diag} of the places that tell the groups apart; ${s.min_diag} are needed.` : ""}
    ${ga === "01" ? " In John 1:1–8:38 it agrees with Codex Vaticanus far less than the other early copies do, and it casts no group vote there." : ""}</p>
  ${w.url ? `<p><a href="${w.url}">Full transcription at IGNTP</a> · <a href="https://github.com/vanja-ivancevic/gospel-of-john-tc/blob/main/data/raw/IGNTP_greek_john_transcriptions/04_${encodeURIComponent(ga)}.xml">copy of the file</a></p>` : ""}
  ${w.near.length ? `<h2>Closest manuscripts</h2><div class="scroll"><table><thead><tr><th scope="col">Manuscript</th><th scope="col">Group</th><th scope="col">Copied</th><th scope="col" class="n">Agreement</th><th scope="col" class="n">Places compared</th><th scope="col"></th></tr></thead><tbody>${w.near.map(x =>
    `<tr><td>${wit(x.ga)}</td><td>${GROUP_NAME[wits.get(x.ga).group]}</td><td>${dateText(wits.get(x.ga))}</td><td class="n">${num(100 * x.agree)}%</td><td class="n">${x.shared}</td><td><a href="${at(c, x.ga)}">compare</a></td></tr>`).join("")}</tbody></table></div>
    <p class="small quiet">Agreement at contested places, where many manuscripts differ. The median for any two manuscripts is ${num(100 * s.median_agreement, 0)}%.</p>` : ""}
  <h2 id="readings">${other ? `Compared with ${esc(other)}` : "Its own readings"}</h2>
  <div class="ctl"><label>Compare with <input type="text" id="with" list="all" value="${esc(other)}" placeholder="e.g. 03"></label><datalist id="all">${[...wits.keys()].sort(bySiglum).map(g => `<option value="${g}">`).join("")}</datalist>
    ${other ? `<a href="${at(c, "")}">Back to the printed text</a>` : ""}<span id="bad" role="alert"></span></div>
  <nav class="strip" aria-label="Chapter">${w.ch.map((n, i) => `<a href="${at(i + 1)}" class="${n ? "" : "none"}"${i + 1 === c ? ' aria-current="true"' : ""} title="${plural(n, "verse")}">${i + 1}</a>`).join("")}</nav>
  ${list}`;
  return {
    title: ga, html, keepScroll: q.has("c"), keepFocus: q.has("c"), ready() {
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
