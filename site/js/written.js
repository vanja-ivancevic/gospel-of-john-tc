// "As written in": one verse in the spelling of one manuscript. Loaded when a reader picks the manuscript.
import { $, $$, load, esc, witnesses, wit, shortName, own, setQuery } from "./core.js";

const RAW = "https://github.com/vanja-ivancevic/gospel-of-john-tc/blob/main/data/raw/IGNTP_greek_john_transcriptions/04_";
const KEY = "john.written";                              // the manuscript picked last, or "" for none
const last = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
const keep = ga => { try { localStorage.setItem(KEY, ga ?? ""); } catch { /* private mode */ } };

const gk = t => `<span class="gk" lang="grc">${esc(t)}</span>`;
const short = t => `<span${t.k ? ` class="over"` : ""}>${esc(t.t)}</span>`;

/** A word that explains itself on hover, tap or focus (tip.js). `say` is the same in plain English. A span,
    because a long correction has to break across lines, which a <button> cannot do. */
const tipped = (cls, inner, html, say) =>
  `<span role="button" tabindex="0" class="${cls}" lang="en" data-tip="${esc(html)}" aria-label="${esc(say)}"><span lang="grc">${inner}</span></span>`;
const gap = t => `[${esc(t.g)}]`;

/** Tokens as plain words, for the inside of a tooltip: "θς (θεος)". */
const words = (list, html) => list.map(t => {
  if (typeof t === "string") return html ? gk(t) : t;
  if (t.g) return gap(t);
  if (t.p) return "";
  const text = html ? `<span class="gk" lang="grc">${short(t)}</span>` : t.t;
  return own(t, "x") ? `${text} (${html && t.k !== "d" ? gk(t.x) : t.x})` : text;
}).filter(Boolean).join(" ");

/** Who corrected, in words. */
function hand(raw, ga, wits) {
  const h = raw.slice(ga.length);
  if (h === "C*") return "the copyist";
  if (h === "C" && ga !== "05") return "a corrector";    // C is one man’s name in 05 only
  if (h === "Csm") return "a second hand";
  const when = wits.get(ga)?.hands?.find(x => x.hand === h)?.when;
  return `hand ${h}${when ? ` (${when})` : ""}`;
}

function correction(t, ga, wits) {
  const made = html => t.c.map(([raw, to]) => {
    const who = esc(hand(raw, ga, wits));
    if (!to) return t.a.length ? `First hand’s text restored by ${who}` : `Removed again by ${who}`;
    const w = words(to, html);
    return !w ? `Deleted by ${who}` : t.a.length ? `Corrected to ${w} by ${who}` : `${w} added by ${who}`;
  });
  const inner = t.a.length ? t.a.map(x => typeof x === "string" ? esc(x) : x.g ? `<i lang="en">${gap(x)}</i>` : x.p ? "" : short(x)).filter(Boolean).join(" ") : "⸆";
  const html = `<div>${t.a.length ? `First hand: ${words(t.a, true)}` : "The first hand has nothing here"}</div>${made(true).map(x => `<div>${x}</div>`).join("")}`;
  return tipped(t.a.length ? "fix" : "fix add", inner, html, `${t.a.length ? words(t.a, false) : "nothing"}. ${made(false).join(". ")}`);
}

function token(t, ga, wits) {
  if (typeof t === "string") return esc(t);
  if (t.g) return `<i class="lost" lang="en">${gap(t)}</i>`;
  if (t.p) return `<span class="page" lang="en" title="The page turns ${t.in ? "inside the word before" : "here"}">${esc(t.p)}</span>`;
  if (t.a) return [correction(t, ga, wits), ...t.a.filter(x => x.p).map(x => token(x, ga, wits))].join(" ");
  if (t.k === "d") return tipped("short", short(t), `The number ${t.x}`, `${t.t}, the number ${t.x}`);
  if (!own(t, "x")) return tipped("short", short(t), "Under a bar, like a sacred name", `${t.t}, under a bar like a sacred name`);
  const what = t.k ? "sacred name, shortened" : t.t.endsWith("¯") ? "the bar stands for ν" : "not written out";
  return tipped("short", short(t), `${gk(t.x)}<div>${what}</div>`, `${t.t}, ${what}: ${t.x}`);
}

/** Punctuation joins the word before it. */
const joins = t => typeof t === "string" && !/[\p{L}[]/u.test(t);
const isAdded = t => !!t.a && !t.a.length;
const survives = t => typeof t === "string" ? !joins(t) : !!t.t || !!t.a?.some(survives);

/** The words correctors added to a verse of which the first hand has none, each hand on a line of its own. */
const additions = (p, ga, wits) => p.t.filter(isAdded).flatMap(t => t.c).map(([raw, to]) => {
  const who = esc(hand(raw, ga, wits));
  return to?.length ? `<p class="small">Added by ${who}:</p><p class="text hand" lang="grc">${line(to, ga, wits)}</p>` : `<p class="small">Removed again by ${who}.</p>`;
}).join("");
const line = (list, ga, wits) => list.map((t, i) => (i && !joins(t) ? " " : "") + token(t, ga, wits)).join("");

function body(row, ga, v, wits) {
  if (!row) {
    if (v.omit?.includes(ga)) return `<p>${wit(ga)} leaves this verse out.</p>`;
    const leaves = `${ga}S`;
    return `<p>This verse is lost in ${wit(ga)}.${v.present.includes(leaves) ? ` Replacement leaves copied later (${wit(leaves)}) have it. They count as a manuscript of their own and are not shown here.` : ""}</p>`;
  }
  const twice = row.copies.length > 1;
  const page = (p, i) => p.p ? `<span class="page" lang="en">${esc(p.p)}${twice ? `, copy ${i + 1}` : ""}</span> ` : "";
  const added = row.copies.every(p => p.t.every(isAdded)), none = !row.copies.some(p => p.t.some(survives));
  const text = row.copies.map((p, i) => added ? `<p class="small">${page(p, i)}</p>` : `<p class="text hand" lang="grc">${page(p, i)}${line(p.t, ga, wits)}</p>`).join("") + (none ? row.copies.map(p => additions(p, ga, wits)).join("") : "");
  const differs = (row.differs ?? []).map(d => `<li>${!d.w ? `Only the collation has ${gk(d.c)}` : !d.c ? `Only the transcription has ${gk(d.w)}` : `${gk(d.w)} in the transcription, ${gk(d.c)} in the collation`}. ${esc(d.why)}</li>`).join("");
  return `${added ? "<p>The first hand leaves this verse out.</p>" : ""}${twice ? "<p>The copyist wrote this verse twice.</p>" : ""}${text}
    ${differs ? `<div class="small"><p>The readings below rest on the collation, which differs from the transcription shown here:</p><ul>${differs}</ul></div>` : ""}
    <p class="small quiet">${esc(shortName(wits.get(ga)))} (${wit(ga)}), ${none ? "" : "first hand, "}after the <a href="${RAW}${encodeURIComponent(ga)}.xml">transcription</a> by the International Greek New Testament Project (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>), rearranged for this page.</p>`;
}

const KEYS = `<details><summary>What the signs mean</summary><ul class="small signs">
  <li><span class="gk">[αβγ]</span> lost letters, supplied by the editors. <span class="gk">[..]</span> lost letters nobody has supplied, one dot for each. <span class="gk">[…]</span> lost letters, their number unknown</li>
  <li><span class="gk">α̣</span> a damaged letter</li>
  <li><span class="gk short over" lang="grc">θς</span> a short form or a number. Point at it, or tap it, for the full word</li>
  <li><span class="gk short" lang="grc">το¯</span> a bar at the end of a line, for the letter ν</li>
  <li><span class="gk" lang="grc">αλ'λα</span> a mark like an apostrophe, set by the copyist</li>
  <li><span class="gk fix" lang="grc">και</span> corrected, <span class="fix">⸆</span> words added. Point or tap for the correction and who made it</li>
  <li><span class="page">f. 248r</span> the page or leaf that begins here, numbered as in the transcription</li></ul>
  <p class="small quiet">These books are written in capitals without spaces. The transcription prints small letters and divides the words. Line ends are not shown.</p></details>`;

export const writtenSection = `<section id="written" aria-labelledby="hw"><h2 id="hw">As written in</h2>
  <p class="small quiet">This verse in the spelling of one manuscript, as its copyist first wrote it.</p>
  <div class="hands" role="group" aria-label="Manuscript"></div><div id="hand" aria-live="polite"></div></section>`;

/** Fill the section for verse `v` of chapter `c`. `asked` is the manuscript named in the address. */
export async function showWritten(c, v, asked) {
  const root = $("#written"), box = $("#hand", root);
  let list, wits;
  try { [list, wits] = await Promise.all([load("written/index.json"), witnesses()]); }
  catch { box.innerHTML = "<p>The list of manuscripts could not be read. Reload the page to try again.</p>"; return; }
  const all = list.order, has = ga => v.present.includes(ga);
  $(".hands", root).innerHTML = all.map(ga => `<button type="button" class="btn${has(ga) ? "" : " none"}" data-ga="${esc(ga)}" aria-pressed="false"><b>${esc(ga)}</b> ${esc(shortName(wits.get(ga)).replace(/^Codex /, ""))}${has(ga) ? "" : `<span class="sr">, verse lost or left out</span>`}</button>`).join("");
  let now = null;
  const pick = async ga => {
    now = ga;
    $$("[data-ga]", root).forEach(b => b.setAttribute("aria-pressed", String(b.dataset.ga === ga)));
    if (!ga) { box.innerHTML = ""; box.removeAttribute("aria-busy"); return; }
    box.setAttribute("aria-busy", "true");
    const slow = setTimeout(() => { if (now === ga) box.innerHTML = `<p class="quiet">Loading ${esc(ga)}…</p>`; }, 250);
    let html;
    try {
      const row = list.chapters[ga].includes(c) ? (await load(`written/${ga}/${c}.json`)).verses[v.v] : null;
      html = body(row, ga, v, wits) + (row ? KEYS : "");
    } catch (e) { console.error(e); html = `<p>The text of ${esc(ga)} could not be read. Select it twice to try again.</p>`; }
    clearTimeout(slow);
    if (now === ga) { box.innerHTML = html; box.removeAttribute("aria-busy"); }        // a later choice wins
  };
  $$("[data-ga]", root).forEach(b => b.onclick = () => {
    const ga = b.dataset.ga === now ? null : b.dataset.ga;
    keep(ga); setQuery({ w: ga }); pick(ga);
  });
  const first = [asked, last()].find(ga => all.includes(ga));
  if (first) await pick(first);
}
