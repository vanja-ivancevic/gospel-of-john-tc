// Chapter as a reading text, and the page of one verse with its apparatus.
import {
  $, $$, load, esc, num, plural, witnesses, GROUPS, GROUP_NAME, KIND, ref, verseHref, step, witnessList, groupBar,
  groupKey, bySiglum, isEarly, wit, grp, ord, gloss, corrector, keeps, KEPT, tally, whoAreThey, shortName, SENSE,
} from "./core.js";
import { writtenSection, showWritten } from "./written.js";

const CHANGE = {
  order: "word order", article: "article", connective: "connective", pronoun: "pronoun", small: "small words",
  form: "form of a word", word: "another word", added: "words added", omitted: "words left out",
  rewritten: "rewritten",
};

const kindOf = u => u.not28 && u.kind === "edition" ? "The groups agree against the collation’s base text" : KIND[u.kind];
const shownText = t => esc(t).replace(/\[(\d+(?:-\d+)?)(?: char)?\]/g, "[about $1 letters lost]");

function greek(v, c) {
  return v.slots.map(([t, i]) => {
    if (i == null) return `<span>${esc(t)}</span>`;
    const u = v.units[i];
    return `<a class="${u.kind}${t ? "" : " gap"}" href="${verseHref(c, v.v, u.id)}" title="${kindOf(u)}">${t ? esc(t) : "⸆"}<span class="sr" lang="en">${t ? "" : "words added here in some manuscripts"}, ${kindOf(u)}</span></a>`;
  }).join(" ");
}

/** What the lines under the Greek mean, drawn with the same lines. */
const marks = `<p class="marks small quiet"><span><u class="split">word</u> groups read differently</span><span><u class="divided">word</u> a group is divided, or all differ from the printed text</span><span><u class="minor">word</u> a few copies differ</span><span><u class="single">word</u> spelling, or one copy</span><span>⸆ some copies add words</span></p>`;

/** Single copies that skip verses, joined into ranges: "2718 (10:4–12)". */
function loners(c, data) {
  const by = {};
  for (const v of data.verses) if (v.omit?.length === 1) (by[v.omit[0]] ??= []).push(v.v);
  const spans = l => l.reduce((o, n) => { const last = o.at(-1); if (last && last[1] === n - 1) last[1] = n; else o.push([n, n]); return o; }, [])
    .map(([a, b]) => a === b ? `${c}:${a}` : `${c}:${a}–${b}`).join(", ");
  const all = Object.keys(by).sort(bySiglum);
  return all.length ? `<p class="small quiet">Single manuscripts also skip verses here: ${all.map(g => `${wit(g)} (${spans(by[g])})`).join("; ")}.</p>` : "";
}

const steps = (prev, next, rel, name) => `${prev ? `<a${rel ? ` rel="prev"` : ` class="btn"`} href="${prev[1]}">← ${prev[0]}</a>` : ""}${next ? `<a${rel ? ` rel="next"` : ` class="btn"`} href="${next[1]}">${next[0]} →</a>` : ""}`;

export async function chapter(c, q) {
  const s = await load("summary.json"), ch = s.chapters.find(x => x.c === c);
  if (!ch) return null;
  const [data, verses] = await Promise.all([load(`chapters/${c}.json`), load("verses.json"), witnesses()]);
  const by = new Map(verses.filter(v => v.c === c).map(v => [v.v, v]));
  const versus = { above: "above the Gospel as a whole", below: "below the Gospel as a whole", includes: ch.outside ? "which does not differ clearly from the Gospel as a whole once all chapters are compared" : "within reach of the Gospel’s average" }[ch.versus];
  const prev = c > 1 && [`John ${c - 1}`, `#/john/${c - 1}`], next = c < s.chapters.length && [`John ${c + 1}`, `#/john/${c + 1}`];
  const html = `
  <div class="crumb"><a href="#/">Map</a><nav aria-label="Previous and next chapter">${steps(prev, next, true)}</nav></div>
  <h1>John ${c}</h1>
  <nav class="strip ch" aria-label="Chapters">${s.chapters.map(x => `<a href="#/john/${x.c}"${x.c === c ? ' aria-current="page"' : ""}>${x.c}</a>`).join("")}</nav>
  <div class="facts">
    <div><b>${ch.split}</b><span>places where the groups read differently</span></div>
    <div><b>${num(ch.d)}</b><span>differences per 100 words between groups (95% interval ${num(ch.lo)}–${num(ch.hi)}), ${versus}</span></div>
    <div><b>${ord(ch.rank)}</b><span>of ${s.chapters.length} chapters by disagreement. The evidence allows any rank from ${ord(ch.rank_lo)} to ${ord(ch.rank_hi)}.</span></div>
  </div>
  <div class="ctl"><label><input type="checkbox" id="en" ${pref("english", true) ? "checked" : ""}> English</label><span class="quiet">Select an underlined word to see its readings.</span></div>
  ${marks}
  <p class="small quiet">The bar under a verse number shows disagreement between groups, in the colours of the <a href="#/">map</a>.</p>
  ${loners(c, data)}
  <ol class="reading">${data.verses.map(v => {
    const m = by.get(v.v), notes = (v.notes ?? []).map(n => `<a href="${verseHref(c, v.v, n.units[0]?.split("/")[1])}">${esc(n.title)}</a>`);
    const more = [v.omit?.length > 1 ? `<a href="${verseHref(c, v.v)}">${v.omit.length} manuscripts leave this verse out</a>, ${m.text} have it.` : "", notes.length ? `Note: ${notes.join(", ")}` : ""].filter(Boolean);
    return `<li id="v${v.v}"><div class="vn"><a href="${verseHref(c, v.v)}" aria-label="${ref(c, v.v)}">${v.v}</a><i class="q${step(m.d, s.heat_breaks)}" data-tip="${esc(`<b>${ref(c, v.v)}</b><div>${num(m.d)} differences per 100 words between groups</div>`)}"></i></div>
      <p class="text" lang="grc">${greek(v, c)}</p><p class="en">${esc(v.en ?? "")}</p>${more.length ? `<p class="small more">${more.join(" ")}</p>` : ""}</li>`;
  }).join("")}</ol>
  <nav class="onward" aria-label="More chapters">${steps(prev, next)}</nav>
  <p class="small quiet">Greek: the base text of the collation, with accents from the SBL Greek New Testament where the two agree. English: World English Bible, which follows the later majority text and can differ from the Greek beside it.</p>`;
  return {
    title: `John ${c}`, html, ready() {
      const sync = () => $(".reading").classList.toggle("alone", !$("#en").checked);
      $("#en").onchange = e => { setPref("english", e.target.checked); sync(); };
      sync();
    },
  };
}

function pref(k, otherwise) { try { return JSON.parse(localStorage.getItem(`john.${k}`)) ?? otherwise; } catch { return otherwise; } }
function setPref(k, v) { try { localStorage.setItem(`john.${k}`, JSON.stringify(v)); } catch { /* private mode */ } }

/** Mark the words of `text` that are not in `base`, in order (longest common subsequence). */
export function diff(base, text) {
  const a = base.split(" "), b = text.split(" ");
  const L = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--)
    L[i][j] = a[i] === b[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  let i = 0; const out = [];
  for (let j = 0; j < b.length; j++) {
    while (i < a.length && a[i] !== b[j] && L[i + 1][j] >= L[i][j + 1]) i++;
    if (i < a.length && a[i] === b[j]) { out.push(esc(b[j])); i++; } else out.push(`<mark>${esc(b[j])}</mark>`);
  }
  return out.join(" ");
}

/** The witnesses of the printed reading are everyone present and not listed elsewhere. */
export function baseWitnesses(v, u) {
  const other = new Set([...(u.gone ?? []), ...u.r.flatMap(r => r.w ?? [])]);
  return v.present.filter(g => !other.has(g));
}
export const witnessesOf = (v, u, r) => r.w ?? baseWitnesses(v, u);

const say = (t, u) => t ? "" : u.lemma ? "left out" : "no word here";
const text = (t, u) => t === u.lemma && u.over && keeps(u.r[0]) ? KEPT : t ? `<span class="gk" lang="grc">${shownText(t)}</span>` : `<i>${say(t, u)}</i>`;

function corrections(list) {
  const all = list.sort(bySiglum).map(corrector), mine = all.filter(c => c.own), later = all.filter(c => !c.own);
  const names = l => [...new Set(l.map(c => `<span title="${esc(c.raw)}">${c.text}</span>`))].join(", ");
  return `${later.length ? `<div>Corrected to this in ${names(later)}</div>` : ""}${mine.length ? `<div>Corrected to this by the copyist in ${names(mine)}</div>` : ""}`;
}

/** The smaller places inside a longer phrase where copies differ. */
const within = (v, u) => {
  const [a, b] = u.id.split("-").map(Number);
  return v.units.filter(x => !x.over && x.r.some(r => !r.base && r.n && !("note" in r))).filter(x => { const [c, d] = x.id.split("-").map(Number); return c >= a && d <= b; });
};

function reading(v, u, r, wits, s, all) {
  const list = witnessesOf(v, u, r), total = Math.max(u.n, 1);
  if (keeps(r)) {                                          // copies that keep the phrase but not all its words
    const inside = within(v, u).map(x => `<a href="${verseHref(u.c, v.v, x.id)}">${x.lemma ? `<span class="gk" lang="grc">${esc(x.lemma)}</span>` : "words added ⸆"}</a>`);
    return `<div class="rd"><div class="what">${KEPT}</div>${groupBar(list, wits, total, all, "phrase not changed as a whole")}<div class="n">${r.n}</div>
      <div class="who"><div>Spelling aside, ${r.exact || "none"} of them ${r.exact < 2 ? "has" : "have"} exactly the printed words${inside.length ? `; the others differ or are damaged inside the phrase. Places inside it: ${inside.join(", ")}` : ""}.</div><details><summary>All ${r.n}</summary>${witnessList(list, wits, s.early_until, 0)}</details>${r.c ? corrections(r.c) : ""}</div></div>`;
  }
  const greek = r.t ? (r.base || !u.lemma ? shownText(r.t) : diff(u.lemma, r.t)) : `<i lang="en">${say(r.t, u)}</i>`;
  const tags = [r.base ? (u.not28 ? "base text" : "printed") : "", r.note === "lectionary" ? "opening formula" : r.note === "unclear" ? "damaged" : "",
    CHANGE[r.change] ?? ""].filter(Boolean).map(t => `<span class="tag">${t}</span>`).join("");
  const skip = r.skip ? `<div>Possible slip of the eye: the words left out sit between two that share <span class="gk" lang="grc">${esc(r.skip)}</span>.</div>` : "";
  const forms = r.forms ? `<details><summary>${plural(r.forms.length, "spelling")}</summary>${r.forms.map(f =>
    `<div><span class="gk" lang="grc">${shownText(f.t) || "–"}</span> ${f.w.length}: ${witnessList(f.w, wits, s.early_until, 8)}</div>`).join("")}</details>` : "";
  const corr = r.c ? corrections(r.c) : "";
  const old = r.base ? [] : list.filter(g => isEarly(wits.get(g), s.early_until)), unsure = old.filter(g => r.vid?.includes(g));
  const doubt = old.length > 1 && 2 * unsure.length >= old.length ? `<div>${unsure.length === old.length ? "All" : unsure.length} of its ${old.length} early copies are uncertain here.</div>` : "";
  const name = `<div class="what"><span class="gk" lang="grc">${greek}</span>${tags}${gloss(r.g)}</div>`;
  if (r.n === 1 && !r.base && list.length === 1) {               // one copy: its number says more than a bar
    const ga = list[0], w = wits.get(ga);
    return `<div class="rd one">${name}<div class="solo"><i class="g-${w.group}"></i>${wit(ga, isEarly(w, s.early_until) ? "early" : "", !!r.vid)}${w.name ? ` <span class="quiet">${esc(shortName(w))}</span>` : ""}</div><div class="n">1</div>${skip || corr || forms ? `<div class="who">${skip}${corr}${forms}</div>` : ""}</div>`;
  }
  return `<div class="rd">${name}${groupBar(list, wits, total, all, r.t || say(r.t, u))}<div class="n">${r.n}</div>
    <div class="who">${list.length ? witnessList(list, wits, s.early_until, 14, r.vid) : ""}${doubt}${skip}${corr}${forms}</div></div>`;
}

function unitCard(v, u, wits, s) {
  const lead = u.lead && ["split", "divided"].includes(u.kind) ? `<div class="lead"><span>Most copies of each group read:</span>${GROUPS.filter(g => g in u.lead).map(g =>
    `<span>${grp(g)} ${u.lead[g] == null ? "<i>divided</i>" : text(u.lead[g], u)}</span>`).join("")}</div>` : "";
  const sbl = u.sbl != null ? `<p class="small quiet">The SBL Greek New Testament prints ${u.sbl ? `<span class="gk" lang="grc">${esc(u.sbl)}</span>` : "nothing"} here.</p>` : "";
  const lessons = u.lessons ? `<p class="small quiet">Counted under no reading, because they have the passage more than once, with different readings: ${u.lessons.sort(bySiglum).map(g => wit(g)).join(", ")}.</p>` : "";
  const note = v.notes?.filter(n => n.units.some(x => x.endsWith(`/${u.id}`))).map(noteBox).join("") ?? "";
  const all = tally(u.r.flatMap(r => witnessesOf(v, u, r)), wits), draw = r => reading(v, u, r, wits, s, all);
  // Readings of a single later copy step back when there are many of them.
  const lone = u.r.filter(r => !r.base && r.n === 1 && !r.note && !isEarly(wits.get(r.w?.[0]), s.early_until)), hide = lone.length >= 3 && lone.length < u.r.length - 1;
  const lost = (u.gone ?? []).filter(g => isEarly(wits.get(g), s.early_until) && !u.lessons?.includes(g)).sort(bySiglum);
  const gone = lost.length ? `<p class="small quiet">Damaged or unreadable here, early copies only: ${lost.map(g => wit(g)).join(", ")}.</p>` : "";
  const same = u.same ? `<p class="small quiet">The Greek differs here in a way English does not show.</p>` : "";
  return `<section class="unit" id="u${u.id}" aria-labelledby="h${u.id}"><header>
    <h3 id="h${u.id}"><span class="gk" lang="grc">${u.lemma ? esc(u.lemma) : "⸆"}</span>${u.lemma ? "" : ` <span class="small quiet">words added here</span>`}${u.over ? ` <span class="tag">whole phrase</span>` : ""}</h3>
    <span class="kind ${u.kind}">${kindOf(u)} <button class="linkish" type="button" data-copy="${u.id}" aria-label="Copy this place as text">copy</button></span></header>
    ${note}${lead}${same}${u.r.filter(r => !hide || !lone.includes(r)).map(draw).join("")}${hide ? `<details class="lone"><summary>${lone.length} readings found in one later manuscript each</summary>${lone.map(draw).join("")}</details>` : ""}${lessons}${gone}${sbl}</section>`;
}
/** A mistake of the published collation that this site puts right. */
const correctedBox = (x, wits, s) => `<aside class="note"><strong>A mistake in the collation, corrected here</strong><p>${esc(x.text)}</p>
  <details><summary>Which ones</summary>${x.first.length ? `<div>Manuscripts: ${witnessList(x.first, wits, s.early_until, 99)}</div>` : ""}${x.later.length ? `<div>Correctors in: ${witnessList(x.later, wits, s.early_until, 99)}</div>` : ""}</details></aside>`;
const noteBox = n => `<aside class="note"><strong>${esc(n.title)}</strong><p>${esc(n.text)}</p></aside>`;

function asText(c, v, u, wits) {
  const lines = u.r.map(r => {
    const w = witnessesOf(v, u, r).sort(bySiglum).map(g => r.vid?.includes(g) ? `${g}vid` : g).join(" ");
    if (keeps(r)) return `phrase not changed as a whole, ${r.exact} of ${r.n} with exactly these words: ${w}`;
    return `${r.t || (r.base && !u.lemma ? "—" : "om.")}${r.base ? " (base)" : ""}: ${w || `${r.n} manuscripts`}`;
  });
  return `${ref(c, v.v)} ${u.lemma || "add."} ] ${lines.join("; ")}\nCollation: Parker, Morrill and Schmid, An Apparatus of the Greek Manuscripts for the ECM of John (IGNTP, version 1.0, 2016)${v.corrected?.some(x => x.unit === u.id) ? ", corrected here from the IGNTP transcriptions" : ""}.\n${location.origin}${location.pathname}${verseHref(c, v.v, u.id)}`;
}

/** Copies with 7:53–8:11 at another place. */
function elsewhere(map, present) {
  const at = {};
  for (const [ga, place] of Object.entries(map)) if (present.includes(ga)) (at[place] ??= []).push(ga);
  const n = Object.values(at).flat().length;
  return n ? `<p>${n} of those that have it have it at another place: ${Object.entries(at).sort((a, b) => b[1].length - a[1].length).map(([place, g]) =>
    `after ${place} ${g.sort(bySiglum).map(x => wit(x)).join(", ")}`).join("; ")}.</p>` : "";
}

function omitBanner(v, m, wits, s) {
  if (!v.omit) return "";
  const list = [...v.omit].sort(bySiglum), early = list.filter(g => isEarly(wits.get(g), s.early_until));
  const lect = list.every(g => g[0] === "L");
  const by = m.omit_by ? Object.entries(m.omit_by).filter(([, [o]]) => o).map(([g, [o, t]]) => `${GROUP_NAME[g]} ${o} of ${o + t}`).join(", ") : "";
  return `<div class="banner"><strong>${plural(list.length, "manuscript")} ${list.length === 1 ? "leaves" : "leave"} this verse out</strong>
    <p>${m.text} have it${early.length ? `. Without it: ${early.map(g => { const w = wits.get(g); return w.name ? `${esc(shortName(w))} (${wit(g)})` : wit(g); }).join(", ")}, copied by ${s.early_until}${early.length < list.length ? `, and ${list.length - early.length} later` : ""}` : ""}.${by ? ` By group: ${by}.` : ""}${lect ? " All of them are lectionaries, where a lesson may simply stop before it." : ""}</p>
    ${m.elsewhere ? elsewhere(m.elsewhere, v.present) : ""}
    ${v.omit_supplied ? `<p>A corrector added it in ${v.omit_supplied.map(g => wit(g)).join(", ")}.</p>` : ""}
    <p class="small">${list.length > 4 ? `<details><summary>All ${list.length}</summary>${witnessList(list, wits, s.early_until, 99)}</details>` : witnessList(list, wits, s.early_until, 99)}</p></div>`;
}

export async function verse(c, n, q) {
  const s = await load("summary.json"), ch = s.chapters.find(x => x.c === c);
  if (!ch || !(n >= 1 && n <= ch.verses)) return null;
  const [data, verses, wits] = await Promise.all([load(`chapters/${c}.json`), load("verses.json"), witnesses()]);
  const i = verses.findIndex(v => v.c === c && v.v === n), m = verses[i], v = data.verses.find(x => x.v === n);
  if (!m || !v) return null;
  const [prev, next] = [verses[i - 1], verses[i + 1]];
  const beyond = m.not_in_sbl && c === 5;                       // 5:4 is base text only
  v.units.forEach(u => { u.c = c; u.not28 = beyond || (c === 5 && n === 3 && +u.id.split("-")[0] >= 20); });
  const main = v.units.filter(u => ["split", "divided", "edition", "minor"].includes(u.kind));
  const one = v.units.filter(u => u.kind === "single"), rest = v.units.filter(u => ["spelling", "lectionary"].includes(u.kind));
  const early = v.present.filter(g => isEarly(wits.get(g), s.early_until)).sort(bySiglum);
  const lost = [...wits.values()].filter(w => isEarly(w, s.early_until) && w.verses >= s.lost_min && !v.present.includes(w.ga) && !v.omit?.includes(w.ga)).map(w => w.ga).sort(bySiglum);
  const target = q.get("u"), hit = v.units.find(u => u.id === target);
  const fold = (list, label, key) => list.length ? `<details class="fold" data-key="${key}" ${pref(key, false) || list.includes(hit) ? "open" : ""}><summary>${label}</summary>${list.map(u => unitCard(v, u, wits, s)).join("")}</details>` : "";
  const long = u => u.over ? 0 : 1, noted = (v.notes ?? []).filter(x => x.units.length);
  main.sort((a, b) => parseInt(a.id) - parseInt(b.id) || long(a) - long(b));
  // where the later text words it differently from the Greek printed here, as the English may do too
  const later = main.filter(u => u.lead?.Byz != null && u.lead.Byz !== u.r[0].t && SENSE.has(u.r.find(r => r.t === u.lead.Byz)?.change));
  const wording = main.filter(u => u.kind === "split" && u.r.some(r => r.g && !u.same)).filter(u => new Set(Object.values(u.lead).filter(t => t != null)).size > 1);
  const brief = wording.slice(0, 4).map(u => {
    const by = new Map();
    for (const g of GROUPS) if (u.lead[g] != null) by.set(u.lead[g], [...(by.get(u.lead[g]) ?? []), g]);
    const means = t => { const r = u.r.find(x => x.t === t); return r && keeps(r) ? KEPT : r?.g ? gloss(r.g) : t ? `<span class="gk" lang="grc">${esc(t)}</span>` : `<i>${say(t, u)}</i>`; };
    return `<li><a href="${verseHref(c, n, u.id)}">${u.lemma ? `<span class="gk" lang="grc">${esc(u.lemma)}</span>` : "words added"}</a> ${[...by].map(([t, g]) => `<span>${g.map(grp).join(" ")} ${means(t)}</span>`).join("")}</li>`;
  }).join("");
  const near = [prev && [`John ${prev.c}:${prev.v}`, verseHref(prev.c, prev.v)], next && [`John ${next.c}:${next.v}`, verseHref(next.c, next.v)]];
  const html = `
  <div class="crumb"><span><a href="#/">Map</a> / <a href="#/john/${c}">John ${c}</a></span><nav aria-label="Previous and next verse" title="The arrow keys ← and → do the same">${steps(...near, true)}</nav></div>
  <h1>${ref(c, n)}</h1>
  <p class="text" lang="grc">${greek(v, c)}</p>
  ${marks}
  ${v.en ? `<p class="en">${esc(v.en)}</p><p class="small quiet">World English Bible, which follows the later majority text.${later.length ? ` That text differs in wording from the Greek above at ${later.map(u => `<a href="${verseHref(c, n, u.id)}">${u.lemma ? `<span class="gk" lang="grc">${esc(u.lemma)}</span>` : "words added ⸆"}</a>`).join(", ")}, so the English may too.` : ""}</p>` : ""}
  ${m.not_in_sbl && !beyond ? `<p class="small quiet">The standard scholarly edition (Nestle-Aland, 28th edition, NA28) prints this verse in double square brackets, as a later addition. The SBL edition leaves it out.</p>` : ""}
  ${noted.length ? `<p>Well-known question here: ${noted.map(x => `<a href="${verseHref(c, n, x.units[0].split("/")[1])}">${esc(x.title)}</a>`).join(", ")}</p>` : ""}
  ${omitBanner(v, m, wits, s)}
  ${(v.notes ?? []).filter(x => !x.units.length).map(noteBox).join("")}
  ${(v.corrected ?? []).map(x => correctedBox(x, wits, s)).join("")}
  <div class="facts">
    <div><b>${m.split} <span class="small quiet">of ${m.places}</span></b><span>places with variation where the groups read differently</span></div>
    ${v.omit ? "" : `<div><b>${m.text}</b><span>manuscripts have this verse, ${m.early} of them copied by ${s.early_until}${early.length ? `: ${early.map(g => wit(g)).join(" ")}` : ""}${lost.length ? `. Page lost: ${lost.map(g => wit(g)).join(" ")}` : ""}</span></div>`}
    <div><b>${num(m.d)}</b><span>differences per 100 words between groups (95% interval ${num(m.lo)}–${num(m.hi)}). The whole Gospel averages ${num(s.gospel.between)}.${m.thin ? ` <b class="thin-note">Little evidence:</b> ${esc(m.thin)}.` : ""}</span></div>
  </div>
  ${brief ? `<h2>Where the groups differ in wording</h2><ul class="brief">${brief}</ul>${wording.length > 4 ? `<p class="small quiet">${wording.length - 4} more below.</p>` : ""}` : ""}
  ${writtenSection}
  <section class="readings"><div class="stick"><h2>Readings</h2>${groupKey()}</div>
  <p class="small quiet">Each bar shows how many manuscripts have a reading, coloured by group. Point at a bar, or tap it, for the numbers. Early manuscripts are in bold. A question mark after a number (P75?) means damaged letters and a probable reading. Words that differ from the printed text are underlined. English meanings are this project’s own working translations, with context in italics (<a href="#/method?s=english">more</a>). P and a number is a papyrus, 0 and a number a book in capital letters, a plain number a later one in small letters, L a book of church lessons.</p>
  ${whoAreThey()}
  ${main.length ? main.map(u => unitCard(v, u, wits, s)).join("") : `<p>No reading here is shared by two or more manuscripts against the printed text.</p>`}
  ${fold(one, `${plural(one.length, "place")} where one manuscript differs`, "single")}
  ${fold(rest, `${plural(rest.length, "place")} with spelling differences or lesson openings only`, "spelling")}</section>
  ${v.latin ? `<h2>In Latin</h2><p>${v.latin.lacks.length} of ${v.latin.lacks.length + v.latin.has} Latin Gospel manuscripts whose text runs on before and after this verse lack it:</p><ul>${v.latin.lacks.map(l =>
    `<li>${esc(l.name ?? l.siglum)} <span class="quiet">(${[l.letter, l.siglum].filter(Boolean).map(esc).join(", ")})</span>${l.date ? `, ${esc(l.date.replace(/\.$/, "").replace(/^[A-Z]/, x => x.toLowerCase()))}` : ""}</li>`).join("")}</ul><p class="small quiet">VL is the number in the Vetus Latina register of Old Latin manuscripts. The Latin copies stand beside the Greek and enter none of the numbers above.</p>` : ""}
  <nav class="onward" aria-label="More verses">${steps(...near)}</nav>
  <p><button class="btn" type="button" id="link">Copy link</button> <button class="btn" type="button" id="cite">Copy citation</button> <a href="john/${c}/${n}/">Plain page</a> <span id="said" role="status" class="small quiet"></span></p>`;
  return {
    title: ref(c, n), html, keepScroll: !!hit, keepFocus: !!hit, ready() {
      const copy = async text => {
        try { await navigator.clipboard.writeText(text); $("#said").textContent = "Copied."; }
        catch { window.prompt("Copy this text:", text); }
      };
      $("#link").onclick = () => copy(location.href);
      $("#cite").onclick = () => copy(`Ivancevic, V. Unstable John, ${ref(c, n)}. Version ${s.version.code}, data ${s.version.data}. ${location.href.split("?")[0]}. Based on D. C. Parker, B. Morrill and U. Schmid, An Apparatus of the Greek Manuscripts for the Editio Critica Maior of the Gospel of John, version 1.0 (International Greek New Testament Project, 2016).`);
      $$("[data-copy]").forEach(b => b.onclick = async () => {
        await copy(asText(c, v, v.units.find(u => u.id === b.dataset.copy), wits));
        b.textContent = "copied"; setTimeout(() => { b.textContent = "copy"; }, 1500);
      });
      showWritten(c, v, q.get("w"));
      $$(".fold").forEach(d => d.ontoggle = () => setPref(d.dataset.key, d.open));
      if (hit) {
        const el = document.getElementById(`u${hit.id}`);
        el.classList.add("hit"); el.tabIndex = -1; el.focus({ preventScroll: true });
        el.scrollIntoView({ block: "start" });
      }
    },
  };
}
