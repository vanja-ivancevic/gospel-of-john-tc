"use strict";
const FAMS = ["f1", "f13", "Byz", "Alexandrian", "other"];
const FAMCOLOR = { f1:"#d62728", f13:"#ff7f0e", Byz:"#7f7f7f", Alexandrian:"#1f77b4", other:"#2ca02c" };
const app = document.getElementById("app");
const crumb = document.getElementById("crumb");
const cache = {};
// each route() call bumps this; views capture their sequence and drop stale renders
let ROUTE_SEQ = 0;
const stale = seq => seq !== ROUTE_SEQ;

async function load(path) {
  if (!cache[path]) {
    cache[path] = fetch("data/" + path).then(r => {
      if (!r.ok) throw new Error(`data/${path} failed (HTTP ${r.status})`);
      return r.json();
    });
    cache[path].catch(() => { delete cache[path]; });  // a failed fetch must not poison the cache
  }
  return cache[path];
}
const esc = s => (s ?? "").toString().replace(/[&<>"]/g, c => ({ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;" }[c]));
const pct = x => (x == null ? "—" : (x * 100).toFixed(0) + "%");
const f3 = x => (x == null ? "—" : x.toFixed(3));
const setTitle = t => { document.title = (t ? t + " · " : "") + "Unstable John"; };

// red (fluid) -> blue (firm): a colour-blind-safe diverging ramp (ColorBrewer RdBu).
const RAMP = [[202,0,32],[244,165,130],[247,247,247],[146,197,222],[5,113,176]];
function heat(v, min, max) {
  const t = Math.max(0, Math.min(1, (v - min) / (max - min)));
  const x = t * (RAMP.length - 1), i = Math.floor(x), f = x - i;
  const a = RAMP[i], b = RAMP[Math.min(i + 1, RAMP.length - 1)];
  return `rgb(${a.map((v,k)=>Math.round(v+(b[k]-v)*f)).join(",")})`;
}
function percentile(arr, p) {
  const s = [...arr].sort((a,b)=>a-b); return s[Math.floor(p/100*(s.length-1))];
}

// Stability colour scale, shared by the heatmap and the list spark bars (computed once from all
// verses so a colour means the same thing everywhere). family = weighed, flat = raw head-count.
let SCALES = null;
function ensureScales(verses) {
  if (SCALES) return SCALES;
  const fam = verses.map(v => v.family_stability).filter(x => x != null);
  const flat = verses.map(v => v.stability).filter(x => x != null);
  SCALES = { family: { lo: percentile(fam, 2), hi: Math.max(...fam) },
             flat:   { lo: percentile(flat, 2), hi: Math.max(...flat) } };
  return SCALES;
}
// Inline horizontal spark bar: length + colour both encode the value on the shared scale.
function spark(val, key) {
  const sc = SCALES && SCALES[key];
  if (val == null || !sc) return `<span class="spark"><b class="spark-num">—</b></span>`;
  const t = Math.max(0, Math.min(1, (val - sc.lo) / (sc.hi - sc.lo)));
  return `<span class="spark" title="${f3(val)}"><span class="spark-track"><span class="spark-fill"
    style="width:${(t*100).toFixed(1)}%;background:${heat(val, sc.lo, sc.hi)}"></span></span>` +
    `<b class="spark-num">${f3(val)}</b></span>`;
}


// ---- heatmap (width-autofit; orientation + metric toggles) ----
// Two stability metrics, the textual-criticism "weighed vs counted" distinction:
//   family = family-vote ("weighed", default headline)   flat = raw head-count agreement ("counted")
const MOBILE = window.matchMedia("(max-width:640px)");
const METRIC_KEY = { family: "family_stability", flat: "stability" };
let HM = null, hmOrient = MOBILE.matches ? "vert" : "horiz", hmUserSet = false, hmMetric = "family";
let HM_CUR = null; // roving tabindex: "c:v" of the one tab-reachable cell
let CONF_RULE = "thin early or independent attestation";
const hmScale = () => HM.scales[hmMetric];
const hmVal = d => d[METRIC_KEY[hmMetric]];
function hmCell(d, c, v) {
  const val = d ? hmVal(d) : null;
  if (val == null) return `<div class="c"></div>`;
  const sc = hmScale(), lc = d.low_conf ? " lowcov" : "";
  return `<div class="c has${lc}" tabindex="-1" role="link" data-go="verse/${d.verse_id}" data-cv="${c}:${v}"
    aria-label="John ${c}:${v}, ${hmMetric==='family'?'family-vote ':''}stability ${f3(val)}${lc?', low confidence':''}"
    style="background:${heat(val, sc.lo, sc.hi)}"></div>`;
}
function renderHeat() {
  const el = document.getElementById("heatmap"); if (!el || !HM) return;
  const vert = hmOrient === "vert", cols = vert ? 21 : HM.maxv;
  let g = `<div class="hm ${vert?"vert":"horiz"}" style="--cols:${cols}"><div class="hh corner"></div>`;
  if (vert) {
    for (let c = 1; c <= 21; c++)
      g += `<div class="hh" tabindex="0" role="link" data-go="chapter/${c}" aria-label="John chapter ${c}">${c}</div>`;
    for (let v = 1; v <= HM.maxv; v++) {
      g += `<div class="rl">${v%5===0?v:""}</div>`;
      for (let c = 1; c <= 21; c++) g += hmCell(HM.byCV[c+":"+v], c, v);
    }
  } else {
    for (let v = 1; v <= HM.maxv; v++) g += `<div class="hh">${v%5===0?v:""}</div>`;
    for (let c = 1; c <= 21; c++) {
      g += `<div class="rl" tabindex="0" role="link" data-go="chapter/${c}" aria-label="John chapter ${c}">${c}</div>`;
      for (let v = 1; v <= HM.maxv; v++) g += hmCell(HM.byCV[c+":"+v], c, v);
    }
  }
  el.innerHTML = g + `</div>`;
  const ob = document.getElementById("hmtoggle");
  if (ob) ob.textContent = vert ? "↔ Horizontal" : "↕ Vertical";
  const mb = document.getElementById("hmmetric");
  if (mb) mb.textContent = hmMetric === "family" ? "Showing: family-vote (weighed)" : "Showing: raw head-count (counted)";
  const sc = hmScale(), leg = document.getElementById("hmlegend");
  if (leg) leg.innerHTML =
    `<span>fluid ≤ ${sc.lo.toFixed(2)}</span><div class="bar"></div><span>${sc.hi.toFixed(2)} firm</span>
     <span class="lc"><i class="hatch"></i> low confidence: ${esc(CONF_RULE)}</span>`;
  const ax = document.getElementById("hmaxis");
  if (ax) ax.innerHTML = vert
    ? `<span>rows ↓ <b>verse</b></span><span>columns → <b>chapter 1-21</b></span>`
    : `<span>rows ↓ <b>chapter 1-21</b></span><span>columns → <b>verse</b></span>`;
  // roving tabindex: exactly one cell is tab-reachable; arrow keys move from there
  const cells = el.querySelectorAll(".c.has");
  let cur = HM_CUR ? el.querySelector(`.c.has[data-cv="${HM_CUR}"]`) : null;
  if (!cur && cells.length) { cur = cells[0]; HM_CUR = cur.dataset.cv; }
  cells.forEach(cell => { cell.tabIndex = cell === cur ? 0 : -1; });
}
// arrow-key movement over the heatmap cells. Horizontal layout: rows are chapters, so left/right
// step through verses and up/down steps through chapters. Vertical layout swaps the two.
function hmMove(cell, key) {
  const vert = hmOrient === "vert";
  const step = {
    ArrowLeft:  vert ? [-1, 0] : [0, -1],
    ArrowRight: vert ? [1, 0]  : [0, 1],
    ArrowUp:    vert ? [0, -1] : [-1, 0],
    ArrowDown:  vert ? [0, 1]  : [1, 0],
  }[key];
  if (!step) return;
  let [c, v] = cell.dataset.cv.split(":").map(Number);
  for (;;) {
    c += step[0]; v += step[1];
    if (c < 1 || c > 21 || v < 1 || v > HM.maxv) return;
    const d = HM.byCV[c + ":" + v];
    if (!d || hmVal(d) == null) continue;         // skip empty (non-extant) cells
    const next = document.querySelector(`#heatmap .c.has[data-cv="${c}:${v}"]`);
    if (!next) return;
    cell.tabIndex = -1;
    next.tabIndex = 0;
    HM_CUR = c + ":" + v;
    next.focus();                                  // focusin shows the tooltip
    return;
  }
}
document.addEventListener("keydown", e => {
  if (!e.key.startsWith("Arrow")) return;
  const cell = e.target.closest ? e.target.closest("#heatmap .c.has") : null;
  if (!cell || !HM) return;
  e.preventDefault();
  hmMove(cell, e.key);
});
MOBILE.addEventListener("change", e => {
  if (hmUserSet) return; hmOrient = e.matches ? "vert" : "horiz"; renderHeat();
});

// hover/focus tooltip for heatmap cells (compact metrics + link to the verse page)
let TIP = null, tipTimer = null;
function ensureTip() {
  if (TIP) return TIP;
  TIP = document.createElement("div"); TIP.className = "hmtip"; TIP.hidden = true;
  TIP.addEventListener("mouseenter", () => clearTimeout(tipTimer));
  TIP.addEventListener("mouseleave", hideTip);
  document.body.appendChild(TIP);
  return TIP;
}
function tipHTML(d) {
  const row = (l, v) => `<div class="t-row"><span>${l}</span><b>${v}</b></div>`;
  return `<div class="t-ref">${esc(d.ref)}${d.low_conf?` <i class="warn">low conf.</i>`:""}</div>
    ${row("Stability (family-vote)", f3(d.family_stability))}
    ${row("Stability (raw count)", f3(d.stability))}
    ${row("Branch split", pct(d.between_family_split))}
    ${row("Witnesses", (d.coverage==null?"—":d.coverage) + ` · ${d.n_early??"—"} early`)}
    <a class="t-more" href="#/verse/${esc(d.verse_id)}">click for more info →</a>`;
}
function showTip(cell) {
  const id = (cell.dataset.go || "").split("/")[1], d = HM && HM.byId[id];
  if (!d) return;
  const t = ensureTip(); clearTimeout(tipTimer); t.innerHTML = tipHTML(d); t.hidden = false;
  const r = cell.getBoundingClientRect(), tw = t.offsetWidth, th = t.offsetHeight;
  let x = r.left + r.width/2 - tw/2, y = r.top - th - 8;
  if (y < 6) y = r.bottom + 8;
  t.style.left = Math.max(6, Math.min(x, window.innerWidth - tw - 6)) + "px";
  t.style.top = y + "px";
}
function hideTip() { tipTimer = setTimeout(() => { if (TIP) TIP.hidden = true; }, 200); }
document.addEventListener("mouseover", e => { const c = e.target.closest(".c.has"); if (c) showTip(c); });
document.addEventListener("mouseout", e => { if (e.target.closest(".c.has")) hideTip(); });
document.addEventListener("focusin", e => { const c = e.target.closest(".c.has"); if (c) showTip(c); });
document.addEventListener("focusout", e => { if (e.target.closest(".c.has")) hideTip(); });
window.addEventListener("scroll", () => { if (TIP) TIP.hidden = true; }, { passive: true });

// witness identity (name + NTVMR link), loaded once from families.json
let WIT = null;
// IGNTP transcriptions render each verse as <span class="verse_number" id="V-John.{ch}.{v}">
// (and force a re-scroll to the hash on load), so we can deep-link straight to the verse.
let VERSE_ANCHOR = "", VERSE_REF = "";
async function witIndex() {
  if (!WIT) {
    WIT = {};
    (await load("families.json")).witnesses.forEach(w => { WIT[w.ga] = w; });
  }
  return WIT;
}
function witChip(ga) {
  const w = (WIT && WIT[ga]) || {};
  const label = w.name ? `${esc(ga)} · ${esc(w.name)}` : esc(ga);
  const fam = w.family ? ` <i style="background:${FAMCOLOR[w.family]||"#999"}"></i>` : "";
  if (!w.url) return `<span class="chip">${label}${fam}</span>`;
  const href = esc(w.url) + VERSE_ANCHOR;
  const tip = VERSE_REF ? `${esc(w.name||ga)}: open its IGNTP transcription at ${esc(VERSE_REF)}`
                        : `${esc(w.name||ga)}: open its IGNTP transcription`;
  return `<a class="chip" href="${href}" target="_blank" rel="noopener" title="${tip}">${label}${fam}</a>`;
}

// ---------------- Overview ----------------
async function overview(seq) {
  setTitle("");
  const [sum, verses] = await Promise.all([load("summary.json"), load("verses.json")]);
  if (stale(seq)) return;
  crumb.innerHTML = "";
  const m = sum.meta, g = sum.gates;
  const stat = (n, l) => `<div class="stat"><div class="n">${n}</div><div class="l">${l}</div></div>`;
  let h = `<h1>Where is the Gospel of John textually unstable?</h1>
    <p class="sub">Scribes copied John by hand for centuries, and the wording drifted. This map shows
    where the surviving Greek manuscripts agree and where they disagree, from a real
    ${m.n_witnesses}-witness collation. Click any verse to read it with the variation marked inline:
    the competing readings and the manuscripts behind each.</p>
    <div class="stats">
      ${stat(m.n_units.toLocaleString(), "variation units")}
      ${stat(m.n_attestations.toLocaleString(), "witness attestations")}
      ${stat(m.n_witnesses, "manuscripts")}
      ${stat(m.n_verses, "verses")}
    </div>
    <div class="note" style="margin:6px 0 14px">A manuscript's value depends on its pedigree, a
      principle Westcott and Hort built modern textual criticism on. About ${m.n_witnesses}
      manuscripts of John are collated here, yet a typical verse is attested by
      ~${m.median_witnesses_per_verse} of them, most near-identical Byzantine copies. Strip out that
      redundancy and a verse rests on about
      <b>${m.eff_families_median} independent family voices</b>. The headline number reflects that: it
      weighs by family. The plain head-count sits beside it, one toggle away on the map.
      <a href="#/about">Read the method.</a></div>
    <div class="defs">
      <div><span class="sw firm"></span><b>Stability (family-vote):</b> the share of manuscript
        <i>families</i> that agree on the wording. Each family gets one vote, so the Byzantine bulk
        counts once. At 1.00 every family agrees. This is the default.</div>
      <div><span class="sw fluid"></span><b>Instability:</b> how divided the tradition is, scored as
        1 minus stability. Higher means more contested.</div>
      <div><b>Raw agreement:</b> the same measure with every witness counted equally, so Byzantine
        copies dominate it. Switch to it with the metric toggle.</div>
      <div><b>Branch split:</b> disagreement that runs <i>between</i> families, the deeper kind of
        variation.</div>
      <div><b>Confidence:</b> how much <i>early and independent</i> evidence survives at a verse. A verse
        with 100 late copies but only a handful of early or non-Byzantine witnesses gets flagged.</div>
    </div>`;

  if (g) h += `<div class="trust"><b>Does the method work?</b> Three checks against textbook
    cases, scribal phenomena it has to recover in the right direction:
    <ul>
      <li><b>Pericope Adulterae</b> (the woman caught in adultery, John 7:53-8:11), the passage absent
        from the oldest manuscripts. It is present here in only <b>${g.pericope_adulterae.target}</b>
        witnesses against <b>${g.pericope_adulterae.rest}</b> for the surrounding text, so the map flags
        it as a later insertion. <span class="gate ${g.pericope_adulterae.passed?"pass":"fail"}">${g.pericope_adulterae.passed?"recovered":"missed"}</span></li>
      <li><b>John 5:4</b> (the angel stirring the pool), a known later addition. It appears only in much
        later copies (median <b>${g.john_5_4.incl_date} CE</b>) and is missing from the earliest
        (median <b>${g.john_5_4.omit_date} CE</b>). <span class="gate ${g.john_5_4.passed?"pass":"fail"}">${g.john_5_4.passed?"recovered":"missed"}</span></li>
      <li><b>Manuscript families:</b> clustering our own collation reproduces the tight f1 and f13
        cores and separates the Byzantine mass, so the coherence metric behaves. The metric checks
        pass; the deployed clustering itself has real limits, described on the
        <a href="#/about">method page</a>.
        <span class="gate ${/PASS/i.test(g.genealogy)?"pass":"fail"}">${/PASS/i.test(g.genealogy)?"validated":esc(g.genealogy)}</span></li>
    </ul></div>`;

  // heatmap (rendered after innerHTML via renderHeat(); orientation is toggleable)
  CONF_RULE = (sum.meta && sum.meta.confidence_rule) || "thin early/independent attestation";
  HM = { scales: ensureScales(verses),
         maxv: Math.max(...verses.map(v => v.verse)), byCV: {}, byId: {} };
  verses.forEach(v => { HM.byCV[v.chapter + ":" + v.verse] = v; HM.byId[v.verse_id] = v; });
  h += `<div class="hm-head"><h2>Stability heatmap</h2><div class="hm-btns">
      <button id="hmmetric" class="hm-toggle" data-hmmetric
        aria-label="Toggle weighed vs counted metric"></button>
      <button id="hmtoggle" class="hm-toggle" data-hmtoggle
        aria-label="Toggle heatmap orientation"></button></div></div>
    <div class="legend" id="hmlegend"></div>
    <div class="hm-axis" id="hmaxis"></div>
    <div class="hm-wrap" id="heatmap"></div>`;

  // hotspot leaderboard: most contested verses by family-vote, excluding low-confidence verses
  const hot = verses.filter(v => v.family_stability != null && !v.low_conf)
    .sort((a,b) => a.family_stability - b.family_stability).slice(0, 12);
  h += `<h2>Most contested verses</h2>
    <p class="sub">Ranked by family-vote instability (how much the manuscript families disagree),
    excluding low-confidence verses. Click to inspect the actual variation.</p>
    <table><thead><tr><th>#</th><th>Verse</th>
      <th class="num" title="One family = one vote (headline)">Stability (family)</th>
      <th class="num" title="Every witness counted equally">Stability (raw)</th>
      <th class="num">Branch split</th><th class="num">Witnesses</th></tr></thead><tbody>`;
  hot.forEach((v, i) => {
    h += `<tr class="clik" data-go="verse/${v.verse_id}"><td>${i+1}</td>
      <td><a href="#/verse/${v.verse_id}">${v.ref}</a></td><td class="spark-cell">${spark(v.family_stability,"family")}</td>
      <td class="spark-cell">${spark(v.stability,"flat")}</td><td class="num">${pct(v.between_family_split)}</td>
      <td class="num">${v.coverage==null?"—":v.coverage.toFixed(0)}</td></tr>`;
  });
  h += `</tbody></table>`;

  // chapter table: family-vote headline, raw alongside
  h += `<h2>By chapter</h2><table><thead><tr><th>Ch</th><th class="num">Verses</th>
    <th class="num" title="Family-vote stability: one family one vote (headline)">Stability (family)</th>
    <th class="num" title="Raw head-count agreement, every witness equal">Stability (raw)</th>
    <th class="num" title="Share of units where the major families disagree">Branch split</th>
    <th class="num">Coverage</th></tr></thead><tbody>`;
  sum.chapters.forEach(c => {
    h += `<tr class="clik" data-go="chapter/${c.chapter}"><td><a href="#/chapter/${c.chapter}">${c.chapter}</a></td>
      <td class="num">${c.n_verses}</td><td class="spark-cell">${spark(c.family_stability,"family")}</td>
      <td class="spark-cell">${spark(c.stability,"flat")}</td>
      <td class="num">${pct(c.between_family_split)}</td>
      <td class="num">${c.coverage==null?"—":c.coverage.toFixed(0)}</td></tr>`;
  });
  h += `</tbody></table>`;
  app.innerHTML = h;
  renderHeat();
}

// ---------------- Chapter ----------------
async function chapter(n, seq) {
  const allv = await load("verses.json"); ensureScales(allv);
  if (stale(seq)) return;
  const verses = allv.filter(v => v.chapter == n);
  if (!verses.length)
    return renderNotFound(Number.isFinite(n)
      ? `No chapter ${n} of John is in the collation. John has 21 chapters.`
      : "That chapter address doesn't match anything in the collation. John has 21 chapters.");
  setTitle(`John ${n}`);
  crumb.innerHTML = `<a href="#/">Overview</a> › John ${n}`;
  let h = `<h1>John ${n}</h1><p class="sub">Click a verse to read it with the variation marked
    inline. <b>Stability (family)</b> = share of manuscript families agreeing (one family one vote);
    <b>(raw)</b> counts every witness equally; <b>branch split</b> = the families disagree.
    † marks low-confidence verses (thin early/independent attestation).</p>
    <table><thead><tr><th>Verse</th><th class="num">Stability (family)</th>
    <th class="num">Stability (raw)</th><th class="num">Branch split</th>
    <th class="num">Coverage</th></tr></thead><tbody>`;
  verses.forEach(v => {
    h += `<tr class="clik" data-go="verse/${v.verse_id}">
      <td><a href="#/verse/${v.verse_id}">${v.ref}</a>${v.low_conf?` <span class="lowmark" title="low confidence">†</span>`:""}</td>
      <td class="spark-cell">${spark(v.family_stability,"family")}</td><td class="spark-cell">${spark(v.stability,"flat")}</td>
      <td class="num">${pct(v.between_family_split)}</td>
      <td class="num">${v.coverage==null?"—":v.coverage.toFixed(0)}</td></tr>`;
  });
  app.innerHTML = h + `</tbody></table>`;
}

// ---------------- Verse drill-down ----------------
function famBar(families) {
  const total = FAMS.reduce((s,f)=>s+(families[f]||0),0) || 1;
  let bar = `<div class="fbar" title="${FAMS.filter(f=>families[f]).map(f=>f+": "+families[f]).join(", ")}">`;
  FAMS.forEach(f => { if (families[f]) bar += `<span style="width:${100*families[f]/total}%;background:${FAMCOLOR[f]}"></span>`; });
  return bar + `</div>`;
}
function readingRow(r) {
  const badge = r.is_lemma ? ["lemma","NA28"] : r.type === "om" ? ["om","omit"]
    : r.type === "subreading" ? ["sub","spelling"] : ["var","variant"];
  const txt = r.text === "om" ? `<span class="grk om">(omits)</span>` : `<span class="grk" lang="grc">${esc(r.text)}</span>`;
  const wits = r.wits && r.wits.length
    ? `<details class="wits"><summary>${r.n_wit} witness${r.n_wit==1?"":"es"}</summary>
       <div class="chips">${r.wits.map(witChip).join("")}</div></details>` : "";
  return `<div class="rdg"><span class="badge ${badge[0]}">${badge[1]}</span>
    <div>${txt}${wits}</div><div class="nw">${r.n_wit}</div>${famBar(r.families)}</div>`;
}
// ECM word index: even numbers address words (word n = index/2), odd numbers address the
// gaps between words (insertion points). Turn the raw indices into a human word position.
function wordLoc(u) {
  const from = u.app_from, to = u.app_to;
  if (from % 2 === 1 || u.lemma === "om")          // odd index = a gap → some witnesses insert here
    return `insertion after word ${Math.floor(from / 2)}`;
  const a = from / 2, b = to / 2;
  return a === b ? `word ${a}` : `words ${a}–${b}`;
}
// Genealogical weight tiers (computed in export from the validated family-vote metric). A
// transmission study ranks variation by how far it reaches across the manuscript families,
// not by raw head-count. Singular readings are kept but tiered low, never hidden.
const WEIGHT = {
  branch:    { label: "between-family split", tip: "Manuscript families divide as blocs: the deepest, branch-level variation." },
  tradition: { label: "tradition vs base",    tip: "The families agree on a reading that departs from the NA28 base text (the base is the outlier)." },
  subfamily: { label: "within-family",        tip: "A minority of witnesses inside one or more families; no family changes its reading." },
  singular:  { label: "singular",             tip: "A single witness diverges, a scribal idiosyncrasy of negligible stemmatic weight." },
};
const isMajor = u => u.weight === "branch" || u.weight === "tradition";
function weightDesc(u) {
  if (u.weight === "branch")    return `${u.n_fam_div} of ${u.n_fam} families read a variant`;
  if (u.weight === "tradition") return `whole tradition departs the base text · ${u.n_variant_wit} witnesses`;
  return u.n_variant_wit === 1 ? "1 witness" : `${u.n_variant_wit} witnesses`;
}
function unitCard(u) {
  const w = WEIGHT[u.weight] || WEIGHT.subfamily;
  const base = u.lemma === "om" ? "" : ` · base text: <b lang="grc">${esc(u.lemma)}</b>`;
  const tag = u.orthographic ? ` <span class="tag">spelling only</span>` : "";
  return `<div class="unit w-${u.weight||"subfamily"}${u.orthographic?" orth":""}" id="u-${esc(u.app_id)}">
    <div class="uh"><span class="wbadge ${u.weight||"subfamily"}" title="${esc(w.tip)}">${w.label}</span>
      ${wordLoc(u)}${base} · ${weightDesc(u)}${tag}</div>
    ${u.readings.map(readingRow).join("")}</div>`;
}
async function verse(vid, seq) {
  const m = /^B04K(\d+)V(\d+)$/.exec(vid || "");
  if (!m || +m[1] < 1 || +m[1] > 21 || +m[2] < 1)
    return renderNotFound("That verse address doesn't match anything in the collation. Try the jump box above, e.g. 3:16.");
  const ch = +m[1], vn = +m[2];
  VERSE_ANCHOR = `#V-John.${ch}.${vn}`; VERSE_REF = `John ${ch}:${vn}`;
  await witIndex();
  if (stale(seq)) return;
  const [idx, detail] = await Promise.all([load("verses.json"), load("chapters/" + ch + ".json")]);
  if (stale(seq)) return;
  const vi = idx.find(v => v.verse_id === vid);
  if (!vi) return renderNotFound(`No verse ${ch}:${vn} is in the collation index.`);
  const vd = detail.verses.find(v => v.verse_id === vid)
    || { units: [], whole_verse: [], slots: [], n_units_total: 0 };
  setTitle(vi.ref);
  const ref = esc(vi.ref);
  crumb.innerHTML = `<a href="#/">Overview</a> › <a href="#/chapter/${ch}">John ${ch}</a> › ${ref}`;
  const M = (l, v, t) => `<div class="m" title="${esc(t||"")}">${l}<br><b>${v}</b></div>`;
  let h = `<h1>${ref}</h1>`;

  // running text with inline variation marks
  if (vd.slots && vd.slots.length) {
    const words = vd.slots.map(s => {
      const wt = s.wt ? " " + s.wt : "";  // major = families diverge here; minor = within-family/singular
      if (s.om) return s.var
        ? `<a class="vw add${wt}" tabindex="0" role="button" data-app="${esc(s.app)}" aria-label="addition point, some witnesses insert text" title="addition point, some witnesses insert text">‸</a>` : "";
      if (!s.var) return `<span class="w">${esc(s.text)}</span>`;
      return `<a class="vw${s.orth?" orth":""}${wt}" tabindex="0" role="button" data-app="${esc(s.app)}"
        aria-label="${s.orth?"spelling variant":"variation"}: ${esc(s.text)}"
        title="${s.orth?"spelling variant":"variation"}, click for readings">${esc(s.text)}</a>`;
    }).filter(Boolean).join(" ");
    h += `<div class="verse-text grk" lang="grc">${words}</div>`;
  }
  if (vd.english) h += `<blockquote class="eng">${esc(vd.english)}
    <cite>World English Bible (public domain), shown for orientation; the Greek units carry the variation</cite></blockquote>`;

  h += `<div class="metricrow">
      ${M("Stability (family-vote)", f3(vi.family_stability), "Share of manuscript families agreeing, one family one vote (the weighed headline)")}
      ${M("Stability (raw count)", f3(vi.stability), "Share of all witnesses on the majority reading ('counted')")}
      ${M("Branch split", pct(vi.between_family_split), "Do the major families disagree with each other?")}
      ${M("Coverage", vi.coverage==null?"—":vi.coverage.toFixed(0), "Manuscripts extant here (raw head-count)")}
      ${M("Early witnesses", vi.n_early==null?"—":vi.n_early, "Witnesses dated 500 CE or earlier, the weightiest evidence")}
      ${M("Families", vi.n_families==null?"—":`${vi.n_families} (eff. ${vi.eff_families??"—"})`, "Distinct families present; effective independent count (Simpson)")}
      ${M("Variation units", `${vd.n_variation_units||0}`,
          `${vd.units.filter(u=>u.weight==="branch").length} between-family · `+
          `${vd.units.filter(u=>u.weight==="tradition").length} tradition-vs-base · `+
          `${vd.units.filter(u=>!isMajor(u)).length} within-family/singular`+
          `${(vd.whole_verse||[]).length?` · ${vd.whole_verse.length} whole-verse`:""}`+
          `, among ${vd.n_units_total||0} apparatus points examined`)}
    </div>
    ${vi.low_conf?`<div class="note warn-note"><b>Low confidence:</b> ${esc(CONF_RULE)}. Read these
       numbers cautiously; the early and independent evidence here is thin.</div>`:""}
    <div class="controls"><label><input type="checkbox" id="hideorth"> Hide spelling-only variation</label></div>
    <div class="fam-key">${FAMS.map(f=>`<span><i style="background:${FAMCOLOR[f]}"></i>${f}</span>`).join("")}</div>`;

  (vd.whole_verse || []).forEach(u => {
    h += `<div class="unit whole" id="u-${esc(u.app_id)}">
      <div class="uh">whole-verse variation: ${u.n_variant_wit} witnesses diverge across the entire verse</div>
      ${u.readings.map(readingRow).join("")}</div>`;
  });
  const sig = vd.units.filter(isMajor), minor = vd.units.filter(u => !isMajor(u));
  if (!vd.units.length && !(vd.whole_verse||[]).length)
    h += `<p class="note">The whole tradition agrees here, with no substantive variation recorded.</p>`;
  if (sig.length)
    h += `<p class="note tier-note">Variation is ordered by <b>genealogical weight</b>: where manuscript
      families divide, the text was genuinely contested; single- or few-witness scribal readings are
      grouped below.</p>`;
  sig.forEach(u => { h += unitCard(u); });
  if (minor.length)
    h += `<details class="minorbox"${sig.length||(vd.whole_verse||[]).length?"":" open"}>
      <summary>${minor.length} minor variant${minor.length===1?"":"s"}: single- or few-witness readings within families <span class="muted">(low genealogical weight)</span></summary>
      <p class="note minor-note">Kept for completeness and scribal-habit study. These include singular
        readings (present in just one manuscript); no manuscript family adopts them as its text, so they
        carry little weight for the transmission history.</p>
      ${minor.map(unitCard).join("")}</details>`;
  app.innerHTML = h;

  const cb = document.getElementById("hideorth");
  if (cb) cb.addEventListener("change", () => app.classList.toggle("no-orth", cb.checked));
}

// ---------------- Families ----------------
async function families(seq) {
  setTitle("Manuscripts & families");
  const [d, sum] = await Promise.all([load("families.json"), load("summary.json")]);
  if (stale(seq)) return;
  const m = sum.meta;
  const unnamed = Math.max(0, m.n_witnesses - d.witnesses.length);
  crumb.innerHTML = `<a href="#/">Overview</a> › Manuscripts & families`;
  let h = `<h1>Manuscript families</h1><p class="sub">Family labels are the published IGNTP lists
    (f1, f13) plus a manual Alexandrian core; "Byz" and "other" come from clustering our own collation.
    The clustering reproduces the f1/f13 cores and isolates the Byzantine mass, which checks the
    coherence metric rather than rediscovering the families. Homogeneity = 1 − mean within-family
    distance (higher = tighter).</p>
    <table><thead><tr><th>Family</th><th class="num">Members</th><th class="num">Homogeneity</th>
    <th>Source</th></tr></thead><tbody>`;
  d.families.forEach(f => {
    h += `<tr><td><i style="display:inline-block;width:10px;height:10px;border-radius:2px;
      background:${FAMCOLOR[f.family]||"#999"};margin-right:6px"></i>${f.family}</td>
      <td class="num">${f.n}</td><td class="num">${f.homogeneity==null?"—":f.homogeneity}</td>
      <td>${esc(f.source||"")}</td></tr>`;
  });
  h += `</tbody></table>
    <h2>Witness genealogy</h2>
    <p class="sub">Neighbor-Joining tree from coherence distances (no molecular-clock assumption);
      leaf colour = family. Downloads, computed from our own collation:
      <a href="assets/john_witnesses.nex" download>distance NEXUS</a> (NeighborNet in SplitsTree),
      <a href="assets/john_witnesses_characters.nex" download>character NEXUS</a> (parsimony/Bayesian
      in PAUP*/MrBayes), <a href="assets/john_witnesses_nj.nwk" download>Newick</a>. Groupings are
      compared against Edmondson's published phylogeny of John in the validation report.</p>
    <img class="tree" src="assets/john_witness_tree.png" alt="witness genealogy tree"
      onerror="this.style.display='none'">
    <h2>Witnesses (${d.witnesses.length})</h2>
    <p class="sub">GA numbers link to the IGNTP/ITSEE transcription of that manuscript. This list
    holds the ${d.witnesses.length} of the ${m.n_witnesses} collated witnesses that carry family and
    date metadata; the remaining ${unnamed} are fragments attested in the apparatus but without
    metadata, and they appear unnamed on verse pages.</p>
    <input class="filter" id="wfilter" type="text" placeholder="Filter by GA number or name…"
      aria-label="Filter witnesses">
    <table id="wtable"><thead><tr><th>GA</th><th>Name</th><th>Family</th>
      <th class="num">Date (CE)</th></tr></thead><tbody>`;
  d.witnesses.forEach(w => {
    const date = w.date_mid == null ? "—" : (w.date_early === w.date_late ? w.date_mid
      : `${w.date_early}-${w.date_late}`);
    const ga = w.url ? `<a href="${esc(w.url)}" target="_blank" rel="noopener">${esc(w.ga)}</a>` : esc(w.ga);
    h += `<tr data-k="${esc((w.ga+" "+(w.name||"")).toLowerCase())}"><td>${ga}</td>
      <td>${esc(w.name||"")}</td><td><i style="display:inline-block;width:9px;height:9px;
      border-radius:2px;background:${FAMCOLOR[w.family]||"#999"};margin-right:5px"></i>${esc(w.family)}</td>
      <td class="num">${date}</td></tr>`;
  });
  app.innerHTML = h + `</tbody></table>`;
  const filt = document.getElementById("wfilter");
  filt.addEventListener("input", () => {
    const q = filt.value.trim().toLowerCase();
    document.querySelectorAll("#wtable tbody tr").forEach(tr => {
      tr.style.display = !q || tr.dataset.k.includes(q) ? "" : "none";
    });
  });
}

// ---------------- Verses index ----------------
async function verses(seq) {
  setTitle("Verses");
  const vs = await load("verses.json"); ensureScales(vs);
  if (stale(seq)) return;
  crumb.innerHTML = `<a href="#/">Overview</a> › Verses`;
  let h = `<h1>All verses</h1><p class="sub">Every verse in John with its stability. Filter by
    reference (“3:16”, or “3:” for the whole chapter) and click to open.</p>
    <input class="filter" id="vfilter" type="text" placeholder="Jump to a verse, e.g. 3:16"
      aria-label="Filter verses by reference">
    <table id="vtable"><thead><tr><th>Verse</th><th class="num">Stability (family)</th>
      <th class="num">Stability (raw)</th><th class="num">Branch split</th>
      <th class="num">Coverage</th></tr></thead><tbody>`;
  vs.forEach(v => {
    h += `<tr class="clik" data-go="verse/${v.verse_id}"
      data-k="${v.chapter}:${v.verse}"><td><a href="#/verse/${v.verse_id}">${v.ref}</a>${v.low_conf?` <span class="lowmark" title="low confidence">†</span>`:""}</td>
      <td class="spark-cell">${spark(v.family_stability,"family")}</td><td class="spark-cell">${spark(v.stability,"flat")}</td>
      <td class="num">${pct(v.between_family_split)}</td>
      <td class="num">${v.coverage==null?"—":v.coverage.toFixed(0)}</td></tr>`;
  });
  app.innerHTML = h + `</tbody></table>`;
  const f = document.getElementById("vfilter"); f.focus();
  f.addEventListener("input", () => {
    const q = f.value.trim().toLowerCase();
    document.querySelectorAll("#vtable tbody tr").forEach(tr => {
      tr.style.display = !q || tr.dataset.k.includes(q) ? "" : "none";
    });
  });
}

// ---------------- About ----------------
async function about(seq) {
  setTitle("Method & scope");
  const sum = await load("summary.json");
  if (stale(seq)) return;
  crumb.innerHTML = `<a href="#/">Overview</a> › Method`;
  const m = sum.meta;
  app.innerHTML = `<h1>Method and reasoning</h1>
    <div class="note"><b>This is a transmission-history study.</b> It maps where the text of John grew
    unstable as scribes copied it. The evidence is copying behaviour, so the project stays silent on
    who wrote John and when. Everything here rebuilds from the open data and code linked below.</div>

    <h2>Data</h2>
    <p>${esc(m.source)}: <b>${m.n_witnesses}</b> Greek witnesses, <b>${m.n_units.toLocaleString()}</b>
    variation units, and <b>${m.n_attestations.toLocaleString()}</b> witness attestations, collated
    against the NA28 base text. Each reading lists the manuscripts that carry it, shown as each
    manuscript's final text once its correctors have had their say. An English verse from the
    public-domain World English Bible runs alongside for orientation; the Greek units carry the
    actual variation.</p>

    <h2>How much independent evidence a verse has</h2>
    <p>Westcott and Hort built modern textual criticism on a simple idea: a manuscript earns its weight
    through its pedigree. This study collates <b>${m.n_witnesses}</b> Greek witnesses, yet a typical verse
    is attested by only ~<b>${m.median_witnesses_per_verse}</b>, and roughly three-quarters of those are
    near-identical Byzantine copies that descend from a shared ancestor and echo one testimony. By
    Simpson's effective count, the same verse rests on about
    <b>${m.eff_families_median} independent family voices</b>.</p>
    <p>The headline number reflects that. Each family casts one plurality vote, and stability is the
    share of families that agree. The plain head-count version sits beside it, one toggle away on the
    heatmap. The two diverge in a telling way: removing the Byzantine weighting barely moves the
    average, yet it reshuffles which verses look firm. A verse can read as settled only because the
    Byzantine bloc agrees with itself.</p>
    <div class="note"><b>A caveat worth your skepticism.</b> Counting the Byzantine majority as a single
    voice is the mainstream critical-text choice, and capable scholars contest it. The Byzantine-priority
    school treats those copies as many fairly independent witnesses. Both views sit on the page so you
    can weigh them yourself.</div>

    <h2>Metrics</h2>
    <ul>
      <li><b>Stability (family-vote):</b> the share of manuscript families agreeing on the wording, one
        family one vote, so the Byzantine bulk counts once. Instability is 1 minus stability.</li>
      <li><b>Stability (raw):</b> the same measure with every witness weighted equally, so Byzantine
        copies dominate it.</li>
      <li><b>Branch split:</b> disagreement that runs <i>between</i> families, the deeper kind of
        variation.</li>
      <li><b>Confidence:</b> how much early and independent evidence survives at a verse, with the raw
        head-count set aside. A verse earns a flag when ${esc(m.confidence_rule)}. Because Byzantine copies
        dominate, the effective number of independent family voices is only about
        ${m.eff_families_median} across most of the gospel, so a verse can carry
        ~${m.median_witnesses_per_verse} witnesses and still
        rest on a thin set of independent voices.</li>
    </ul>
    <p>Each manuscript counts once per unit, so a codex's own corrector can never pull it onto two sides
    of the same variant. Orthographic sub-variants count as agreement.</p>

    <h2>Reading a verse</h2>
    <p>On a verse page the Greek runs across the top with the variation points marked. Coloured words
    carry substantive variation, fainter ones are spelling only, and a <b>‸</b> caret marks where some
    witnesses insert text. Click any mark to jump to its readings and the manuscripts behind each. The
    sigla link to the IGNTP/ITSEE transcription of that manuscript.</p>

    <h2>Manuscript families</h2>
    <p>The labels f1 and f13 come from the published IGNTP lists and the Alexandrian core is set by
    hand; "Byzantine" and "other" come from clustering our own collation through pre-genealogical
    coherence, the same starting point as Münster's CBGM. The clustering reproduces the tight f1 and f13
    cores and isolates the Byzantine mass, so it checks that the coherence metric behaves rather than
    rediscovering the families from scratch. <b>Hard families are a simplification.</b> Modern method
    (CBGM) treats the tradition as a web of relationships, so read the buckets as a rough map of the
    real genealogy. Each witness carries a provenance flag that says whether its family came from a
    published list or from our clustering.</p>

    <h2>Validation and honesty</h2>
    <p>The method has to recover known scribal phenomena in the right direction: the <b>Pericope
    Adulterae</b> (absent from the oldest manuscripts) and <b>John 5:4</b> (carried only by later
    copies). The pipeline aborts rather than publish if either gate fails. Silhouette and bootstrap
    scores then check whether our distance metric groups the published f1/f13 lists together; the labels
    themselves come from those lists, so the checks score the metric while taking the assignment as
    given, and at the deployed cut the agreement with the published labels (ARI) is low, which the
    validation report states openly.
    Leave-one-family-out and bootstrap intervals stress-test the findings. Confound controls (verse
    position, coverage, Synoptic parallels) explain only a few percent of the variance, so most variation
    is unit-by-unit and the surviving effects are small. We report nulls and small effects plainly, and
    the generated validation reports in the repository record each methodological choice and its limits.</p>

    <h2>Limitations</h2>
    <ul>
      <li>Greek witnesses only (papyri, majuscules, minuscules, and some lectionaries); versions and
        patristic citations are left aside. The ${m.n_witnesses} witnesses are the ECM's curated
        selection of the full Greek tradition, which runs past 1,900 witnesses; the edition screens
        that list for redundancy by design.</li>
      <li>Manuscript dates are NTVMR century estimates, so the date test inherits that uncertainty.</li>
      <li>The families are an approximation (see above), and "other" is a residual bucket.</li>
      <li>The English follows the verse for orientation; the Greek units carry the variation.</li>
    </ul>
    <h2>Reproducibility</h2>
    <p>One command rebuilds every table, figure, report, and this dashboard from the raw apparatus. The
    pipeline is seeded and deterministic, so it produces identical output across runs. The generated
    reports in the repository (<code>reports/REPORT.md</code>, <code>reports/genealogy/VALIDATION.md</code>)
    record every methodological choice and the reasoning behind it. They also mark the
    judgment calls, such as weighing the Byzantine majority as one voice, and spell out the limits of
    each validation check.</p>
    <p class="sub">The full pipeline and this site are open source at
    <a href="https://github.com/vanja-ivancevic/gospel-of-john-tc" target="_blank"
    rel="noopener">github.com/vanja-ivancevic/gospel-of-john-tc</a>. The genealogy here is computed
    from the collation itself.</p>

    <h2>Sources and prior work</h2>
    <p>This is a packaging layer over other people's scholarship. The data is the IGNTP/INTF
    <b>Editio Critica Maior</b> apparatus of John (Parker, Morrill &amp; Schmid 2016) with dates from
    the INTF Liste. The family lists come from the IGNTP <i>iohannes</i> edition and the definitive
    studies of each family in John: <b>Welsby 2014</b> (Family 1) and <b>Perrin 2018</b> (Family 13).
    The genealogical methods trace to <b>Mink's CBGM</b> (Wasserman &amp; Gurry 2017); the closest prior
    work on the ECM of John is <b>Edmondson 2019</b>, whose published phylogeny we compare our groupings
    against. Open tooling: open-cbgm and teiphy (McCollum &amp; Turnbull). The Pericope Adulterae case
    leans on Knust &amp; Wasserman 2019. The methods are standard; the contribution is the reproducible,
    family-weighted stability map, and none of it has been peer-reviewed.</p>`;
}

// ---------------- Router + interactions ----------------
function go(route) { location.hash = "#/" + route; }
window.go = go;

// delegated navigation (keyboard + mouse) for any [data-go] element
function fireGo(el) { if (el && el.dataset.go) go(el.dataset.go); }
document.addEventListener("click", e => {
  const tg = e.target.closest("[data-hmtoggle]");
  if (tg) { hmOrient = hmOrient === "vert" ? "horiz" : "vert"; hmUserSet = true; renderHeat(); return; }
  const mt = e.target.closest("[data-hmmetric]");
  if (mt) { hmMetric = hmMetric === "family" ? "flat" : "family"; renderHeat(); return; }
  const nav = e.target.closest("[data-go]"); if (nav) { fireGo(nav); return; }
  const vw = e.target.closest(".vw[data-app]");
  if (vw) { e.preventDefault(); focusUnit(vw.dataset.app); }
});
document.addEventListener("keydown", e => {
  if (e.key !== "Enter" && e.key !== " ") return;
  const el = e.target.closest("[data-go], .vw[data-app]");
  if (!el) return;
  e.preventDefault();
  if (el.dataset.go) fireGo(el); else focusUnit(el.dataset.app);
});
function focusUnit(app_id) {
  const el = document.getElementById("u-" + app_id);
  if (!el) return;
  const d = el.closest("details");           // a singular/minor unit lives in the collapsed box
  if (d && !d.open) d.open = true;
  el.scrollIntoView({ behavior: "smooth", block: "center" });
  el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
}

// jump-to-verse search
const jump = document.getElementById("jump");
if (jump) jump.addEventListener("submit", e => {
  e.preventDefault();
  const q = document.getElementById("jumpq").value.trim();
  const m = q.match(/^(\d{1,2})\s*[:.\s]\s*(\d{1,3})$/);
  if (m) return go(`verse/B04K${+m[1]}V${+m[2]}`);
  const c = q.match(/^(\d{1,2})$/);
  if (c && +c[1] >= 1 && +c[1] <= 21) return go(`chapter/${+c[1]}`);
});

function setActiveNav(key) {
  document.querySelectorAll("nav a[data-nav]").forEach(a =>
    a.classList.toggle("active", a.dataset.nav === key));
}
function renderNotFound(msg) {
  setTitle("Not found");
  setActiveNav("");
  crumb.innerHTML = `<a href="#/">Overview</a> › Not found`;
  app.innerHTML = `<h1>Nothing at this address</h1>
    <p class="note">${esc(msg || "No verse, chapter, or page matches this address. Check the link and try again.")}</p>
    <p><a href="#/">Back to the overview</a></p>`;
}
function renderError(e) {
  setTitle("Error");
  setActiveNav("");
  crumb.innerHTML = `<a href="#/">Overview</a> › Error`;
  const msg = e && e.message ? e.message : "unknown error";
  app.innerHTML = `<h1>This view failed to load</h1>
    <p class="note">The data behind this view did not arrive: ${esc(msg)}. The site reads precomputed
    JSON from <code>data/</code>, so a missing file or a dropped network request will do it.</p>
    <p><a href="#/">Back to the overview</a> or
    <button id="retry" class="hm-toggle" type="button">retry this view</button></p>`;
  const b = document.getElementById("retry");
  if (b) b.addEventListener("click", () => route());
}
async function route() {
  if (TIP) TIP.hidden = true;
  const seq = ++ROUTE_SEQ;
  const h = (location.hash || "#/").slice(2);
  window.scrollTo(0, 0);
  try {
    if (h === "" || h === "/") { setActiveNav(""); await overview(seq); }
    else if (h.startsWith("chapter/")) { setActiveNav(""); await chapter(+h.split("/")[1], seq); }
    else if (h.startsWith("verse/")) { setActiveNav(""); await verse(h.split("/")[1], seq); }
    else if (h === "verses") { setActiveNav("verses"); await verses(seq); }
    else if (h === "families") { setActiveNav("families"); await families(seq); }
    else if (h === "about") { setActiveNav("about"); await about(seq); }
    else { setActiveNav(""); await overview(seq); }
  } catch (e) {
    if (seq === ROUTE_SEQ) renderError(e);   // a newer route owns the page; let it render
  }
}
window.addEventListener("hashchange", route);
route();
