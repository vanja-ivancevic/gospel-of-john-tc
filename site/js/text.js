// Chapter as a reading text, and the page of one verse with its apparatus.
import {
  $, $$, load, esc, num, plural, witnesses, GROUP_NAME, KIND, ref, verseHref, step, witnessList, groupBar,
  groupKey, bySiglum, isEarly, wit,
} from "./core.js";

const CHANGE = {
  order: "word order", article: "article", connective: "connective", pronoun: "pronoun", small: "small words",
  form: "form of a word", word: "another word", added: "words added", omitted: "words left out",
  rewritten: "rewritten",
};

function greek(v, c) {
  return v.slots.map(([t, i]) => {
    if (i == null) return `<span>${esc(t)}</span>`;
    const u = v.units[i];
    return `<a class="${u.kind}${t ? "" : " gap"}" href="${verseHref(c, v.v, u.id)}" title="${KIND[u.kind]}"${t ? "" : ` aria-label="words added here in some manuscripts"`}>${t ? esc(t) : "⸆"}</a>`;
  }).join(" ");
}

export async function chapter(c, q) {
  const s = await load("summary.json"), ch = s.chapters.find(x => x.c === c);
  if (!ch) return null;
  const [data, verses] = await Promise.all([load(`chapters/${c}.json`), load("verses.json")]);
  const by = new Map(verses.filter(v => v.c === c).map(v => [v.v, v]));
  const versus = { above: "above the Gospel as a whole", below: "below the Gospel as a whole", includes: ch.outside ? "which does not differ clearly from the Gospel as a whole once all chapters are compared" : "within reach of the Gospel’s average" }[ch.versus];
  const html = `
  <div class="crumb"><a href="#/">Map</a><nav aria-label="Chapters">${c > 1 ? `<a rel="prev" href="#/john/${c - 1}">← John ${c - 1}</a>` : ""}${c < s.chapters.length ? `<a rel="next" href="#/john/${c + 1}">John ${c + 1} →</a>` : ""}</nav></div>
  <h1>John ${c}</h1>
  <div class="facts">
    <div><b>${num(ch.d)}</b>places per 100 words where groups differ (95% interval ${num(ch.lo)}–${num(ch.hi)}), ${versus}</div>
    <div><b>${ch.split}</b>places where the groups have different leading readings</div>
    <div><b>${ch.rank} <span class="small quiet">of ${s.chapters.length}</span></b>rank by disagreement; ${ch.rank_lo} to ${ch.rank_hi} are all plausible</div>
  </div>
  <div class="ctl"><label><input type="checkbox" id="en" ${pref("english", true) ? "checked" : ""}> English</label>
    <span class="quiet">Underlined words vary. Dark lines mark places where the groups read differently, dots mark spelling or one manuscript, ⸆ marks added words.</span></div>
  <ol class="reading">${data.verses.map(v => {
    const m = by.get(v.v);
    return `<li id="v${v.v}"><div class="vn"><a href="${verseHref(c, v.v)}" aria-label="${ref(c, v.v)}">${v.v}</a><i class="q${step(m.d, s.heat_breaks)}" title="${num(m.d)} places per 100 words"></i></div>
      <div><p class="text" lang="grc">${greek(v, c)}</p>${v.omit ? `<p class="small"><a href="${verseHref(c, v.v)}">${plural(m.omit, "manuscript")} ${m.omit === 1 ? "leaves" : "leave"} this verse out</a></p>` : ""}<p class="en">${esc(v.en ?? "")}</p></div></li>`;
  }).join("")}</ol>
  <p class="small quiet">Greek: the base text of the collation, with accents from the SBL Greek New Testament where the two agree. English: World English Bible, which follows the later majority text and can differ from the Greek above it.</p>`;
  return {
    title: `John ${c}`, html, ready() {
      const sync = () => { $$(".reading .en").forEach(p => { p.hidden = !$("#en").checked; }); };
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

const say = (t, u, r) => t ? null : r.base && !u.lemma ? "no word here" : "left out";

function reading(v, u, r, wits, s) {
  const list = witnessesOf(v, u, r), total = Math.max(u.n, 1);
  const text = r.t ? (r.base || !u.lemma ? esc(r.t) : diff(u.lemma, r.t)) : `<i>${say(r.t, u, r)}</i>`;
  const tags = [r.base ? (u.not28 ? "base text" : "printed") : "", r.note === "lectionary" ? "opening formula" : r.note === "unclear" ? "damaged" : "",
    CHANGE[r.change] ?? ""].filter(Boolean).map(t => `<span class="tag">${t}</span>`).join("");
  const skip = r.skip ? `<div>Possible slip of the eye: the words left out sit between two that share <span class="gk" lang="grc">${esc(r.skip)}</span>.</div>` : "";
  const forms = r.forms ? `<details><summary>${plural(r.forms.length, "spelling")}</summary>${r.forms.map(f =>
    `<div><span class="gk" lang="grc">${esc(f.t) || "–"}</span> ${f.w.length}: ${witnessList(f.w, wits, s.early_until, 8)}</div>`).join("")}</details>` : "";
  const corr = r.c ? `<div>Corrected to this in ${r.c.sort(bySiglum).map(esc).join(", ")}</div>` : "";
  const implied = r.implied ? `<div>${r.implied} of these are counted from the smaller places inside this stretch.</div>` : "";
  return `<div class="rd"><div class="gk"><span lang="grc">${text}</span>${tags}</div>${groupBar(list, wits, total)}<div class="n">${r.n}</div>
    <div class="who">${list.length ? witnessList(list, wits, s.early_until) : ""}${skip}${corr}${forms}${implied}</div></div>`;
}

function unitCard(v, u, wits, s) {
  const lead = u.lead && ["split", "divided"].includes(u.kind) ? `<p class="small quiet">Leading reading: ${Object.entries(u.lead).map(([g, t]) =>
    `${GROUP_NAME[g]} ${t == null ? "divided" : `<span class="gk" lang="grc">${esc(t) || "–"}</span>`}`).join(" · ")}</p>` : "";
  const sbl = u.sbl != null ? `<p class="small quiet">The SBL Greek New Testament prints ${u.sbl ? `<span class="gk" lang="grc">${esc(u.sbl)}</span>` : "nothing"} here.</p>` : "";
  const lessons = u.lessons ? `<p class="small quiet">Counted under no reading, because their lessons differ here: ${u.lessons.sort(bySiglum).map(g => wit(g)).join(", ")}.</p>` : "";
  const note = v.notes?.filter(n => n.units.some(x => x.endsWith(`/${u.id}`))).map(noteBox).join("") ?? "";
  return `<section class="unit" id="u${u.id}" aria-labelledby="h${u.id}"><header>
    <h3 id="h${u.id}" class="gk"><span lang="grc">${u.lemma ? esc(u.lemma) : "⸆"}</span>${u.lemma ? "" : ` <span class="small quiet">added words</span>`}</h3>
    <span class="kind ${u.kind}">${KIND[u.kind]} <button class="linkish" type="button" data-copy="${u.id}" aria-label="Copy this place as text">copy</button></span></header>
    ${note}${lead}${u.r.map(r => reading(v, u, r, wits, s)).join("")}${lessons}${sbl}</section>`;
}
const noteBox = n => `<aside class="note"><strong>${esc(n.title)}</strong><p>${esc(n.text)}</p></aside>`;

function asText(c, v, u, wits) {
  const lines = u.r.map(r => {
    const w = witnessesOf(v, u, r).sort(bySiglum).join(" ");
    return `${r.t || (r.base && !u.lemma ? "—" : "om.")}${r.base ? " (base)" : ""}: ${w || `${r.n} manuscripts`}`;
  });
  return `${ref(c, v.v)} ${u.lemma || "add."} ] ${lines.join("; ")}\n${location.origin}${location.pathname}${verseHref(c, v.v, u.id)}`;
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
    <p>${m.text} have it${early.length ? `. Without it: ${early.map(g => wit(g)).join(", ")}, copied by ${s.early_until}${early.length < list.length ? `, and ${list.length - early.length} later` : ""}` : ""}.${by ? ` By group: ${by}.` : ""}${lect ? " All of them are lectionaries, where a lesson may simply stop before it." : ""}</p>
    ${m.elsewhere ? elsewhere(m.elsewhere, v.present) : ""}
    ${v.omit_supplied ? `<p>A corrector added it in ${v.omit_supplied.map(esc).join(", ")}.</p>` : ""}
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
  v.units.forEach(u => { u.not28 = beyond || (c === 5 && n === 3 && +u.id.split("-")[0] >= 20); });
  const main = v.units.filter(u => ["split", "divided", "edition", "minor"].includes(u.kind));
  const one = v.units.filter(u => u.kind === "single"), rest = v.units.filter(u => ["spelling", "lectionary"].includes(u.kind));
  const early = v.present.filter(g => isEarly(wits.get(g), s.early_until)).sort(bySiglum);
  const target = q.get("u"), hit = v.units.find(u => u.id === target);
  const fold = (list, label, key) => list.length ? `<details class="fold" data-key="${key}" ${pref(key, false) || list.includes(hit) ? "open" : ""}><summary>${label}</summary>${list.map(u => unitCard(v, u, wits, s)).join("")}</details>` : "";
  const long = u => u.over ? 0 : 1;
  main.sort((a, b) => long(a) - long(b) || parseInt(a.id) - parseInt(b.id));
  const html = `
  <div class="crumb"><span><a href="#/">Map</a> / <a href="#/john/${c}">John ${c}</a></span><nav aria-label="Verses">${prev ? `<a rel="prev" href="${verseHref(prev.c, prev.v)}">← ${prev.c}:${prev.v}</a>` : ""}${next ? `<a rel="next" href="${verseHref(next.c, next.v)}">${next.c}:${next.v} →</a>` : ""}</nav></div>
  <h1>${ref(c, n)}</h1>
  <p class="text" lang="grc">${greek(v, c)}</p>
  ${v.en ? `<p class="en">${esc(v.en)} <span class="small">(World English Bible, from the later majority text)</span></p>` : ""}
  ${beyond ? `<p class="small quiet">NA28 does not print this verse. The Greek above comes from the collation, which includes it for comparison.</p>` : m.not_in_sbl ? `<p class="small quiet">NA28 prints this verse in double square brackets, as a later addition. The SBL edition leaves it out.</p>` : ""}
  ${omitBanner(v, m, wits, s)}
  ${(v.notes ?? []).filter(x => !x.units.length).map(noteBox).join("")}
  <div class="facts">
    <div><b>${num(m.d)}</b>places per 100 words where two manuscripts from different groups differ (95% interval ${num(m.lo)}–${num(m.hi)}; whole Gospel ${num(s.gospel.between)})</div>
    <div><b>${m.split}</b>${m.split === 1 ? "place" : "places"} where the groups have different leading readings, of ${m.places} with any variation</div>
    <div><b>${m.text}</b>manuscripts have text here, ${m.early} of them copied by ${s.early_until}${early.length ? `: ${early.map(g => wit(g)).join(" ")}` : ""}</div>
  </div>
  ${m.thin ? `<p class="small"><b>Little evidence:</b> ${esc(m.thin)}. Read the numbers here with care.</p>` : ""}
  <h2>Readings</h2>
  ${groupKey()}
  <p class="small quiet">Bars show how many manuscripts have a reading, coloured by group. Early manuscripts are in bold. Words that differ from the printed text are underlined.</p>
  ${main.length ? main.map(u => unitCard(v, u, wits, s)).join("") : `<p>No reading here is shared by two or more manuscripts against the printed text.</p>`}
  ${fold(one, `${plural(one.length, "place")} where one manuscript differs`, "single")}
  ${fold(rest, `${plural(rest.length, "place")} with spelling differences or lesson openings only`, "spelling")}
  ${v.latin ? `<h2>In Latin</h2><p>${v.latin.lacks.length} of ${v.latin.lacks.length + v.latin.has.length} Latin Gospel manuscripts with text on both sides lack this verse: ${v.latin.lacks.map(esc).join(", ")}. They are listed as evidence beside the Greek and enter none of the numbers above.</p>` : ""}
  <p><button class="btn" type="button" id="link">Copy link</button> <span id="said" role="status" class="small quiet"></span></p>`;
  return {
    title: ref(c, n), html, keepScroll: !!hit, keepFocus: !!hit, ready() {
      const copy = async text => {
        try { await navigator.clipboard.writeText(text); $("#said").textContent = "Copied."; }
        catch { window.prompt("Copy this text:", text); }
      };
      $("#link").onclick = () => copy(location.href);
      $$("[data-copy]").forEach(b => b.onclick = async () => {
        await copy(asText(c, v, v.units.find(u => u.id === b.dataset.copy), wits));
        b.textContent = "copied"; setTimeout(() => { b.textContent = "copy"; }, 1500);
      });
      $$(".fold").forEach(d => d.ontoggle = () => setPref(d.dataset.key, d.open));
      if (hit) {
        const el = document.getElementById(`u${hit.id}`);
        el.classList.add("hit"); el.tabIndex = -1; el.focus({ preventScroll: true });
        el.scrollIntoView({ block: "start" });
      }
    },
  };
}
