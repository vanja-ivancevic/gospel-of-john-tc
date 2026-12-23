// What the box in the header finds when the text is not a reference: manuscripts, notes and words.
import { $, load, esc, witnesses, plural, siglum, ref, verseHref, fullName, dateText, whereTo, GROUP_NAME } from "./core.js";

const plain = t => t.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/ς/g, "σ").replace(/[’'“”]/g, "").replace(/-/g, " ").trim();
const LIMIT = 50;

export async function find(q) {
  const asked = (q.get("q") ?? "").trim(), want = plain(asked);
  const [wits, notes, words] = await Promise.all([witnesses(), load("notes.json"), load("search.json")]);
  const ga = siglum(asked), greek = /\p{Script=Greek}/u.test(want);
  const books = want.length < 2 && !wits.has(ga) ? [] : [...wits.values()].filter(w => w.ga === ga || (want.length > 2 && !greek && plain(w.name ?? "").includes(want)) || (want.length > 3 && !greek && plain(w.kept ?? "").includes(want)));
  const told = want.length < 3 ? [] : notes.notes.filter(n => plain(`${n.title} ${n.text}`).includes(want));
  const edge = t => ` ${plain(t).replace(/[^\p{L}\p{N}]+/gu, " ")} `, has = t => edge(t).includes(` ${want}`);
  const verses = want.length < 2 || /^\d/.test(want) ? [] : words.filter(v => greek ? has(v.g) : has(v.en));
  const beside = greek ? words.map(v => ({ ...v, hit: v.x.filter(has) })).filter(v => v.hit.length) : [];
  const mark = t => {                                    // mark the words that begin with what was asked
    const n = want.split(" ").length, w = t.split(" ");
    for (let i = 0; i + n <= w.length; i++) if (edge(w.slice(i, i + n).join(" ")).startsWith(` ${want}`)) { for (let j = i; j < i + n; j++) w[j] = `\u0001${w[j]}\u0002`; i += n - 1; }
    return esc(w.join(" ")).replace(/\u0001/g, "<b>").replace(/\u0002/g, "</b>");
  };
  const list = (rows, one) => `<ul class="hits">${rows.slice(0, LIMIT).map(one).join("")}</ul>${rows.length > LIMIT ? `<p class="small quiet">The first ${LIMIT} of ${rows.length}.</p>` : ""}`;
  const part = (name, rows, one) => rows.length ? `<h2>${name} <span class="small quiet">${rows.length}</span></h2>${list(rows, one)}` : "";
  const found = books.length + told.length + verses.length + beside.length;
  return {
    title: `Search: ${asked}`,
    html: `<h1>Search</h1>
    <form class="ctl" id="again"><label>Verse, word or manuscript <input type="text" id="qq" value="${esc(asked)}"></label><button class="btn">Search</button><span id="no" role="alert"></span></form>
    ${found ? "" : `<p>Nothing found for “${esc(asked)}”. Try a verse such as 3:16, an English or Greek word, or a manuscript such as P66 or Sinaiticus.</p>`}
    ${part("Manuscripts", books, w => `<li><a href="#/ms/${w.ga}">${esc(fullName(w))}</a> <span class="quiet">${dateText(w)}, ${GROUP_NAME[w.group]}</span></li>`)}
    ${part("Notes", told, n => { const [c, v] = n.verse.split(":"); return `<li><a href="${verseHref(c, v, n.units[0]?.split("/")[1])}">John ${n.verse}</a> ${esc(n.title)}</li>`; })}
    ${part(greek ? "In the printed text" : "In the English text", verses, v => `<li><a href="${verseHref(v.c, v.v)}">${ref(v.c, v.v)}</a> ${greek ? `<span class="gk" lang="grc">${mark(v.g)}</span>` : mark(v.en)}</li>`)}
    ${part("In other readings", beside, v => `<li><a href="${verseHref(v.c, v.v)}">${ref(v.c, v.v)}</a> <span class="gk" lang="grc">${v.hit.slice(0, 4).map(mark).join(" · ")}</span></li>`)}
    ${found ? `<p class="small quiet">${plural(found, "result")}. Words are matched from their beginning, Greek without accents. English: World English Bible.</p>` : ""}`,
    ready() {
      $("#again").onsubmit = async e => {
        e.preventDefault();
        try { location.hash = await whereTo($("#qq").value); $("#no").textContent = ""; } catch (err) { $("#no").textContent = err.message; }
      };
    },
  };
}
