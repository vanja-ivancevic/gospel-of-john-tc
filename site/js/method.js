import { $, load, esc, num, plural } from "./core.js";
import { md } from "./overview.js";

const PARTS = { material: "The material", written: "As written in", english: "The English", measured: "What is measured", groups: "The groups", numbers: "Manuscript numbers",
  dates: "Dates", checks: "Checks", results: "More results", limits: "Limits", download: "Download", cite: "How to cite", sources: "Sources" };
const h2 = k => `<h2 id="${k}">${PARTS[k]}</h2>`;

export async function method(q) {
  const [s, own] = await Promise.all([load("summary.json"), load("written/index.json")]), c = s.corpus, g = s.gospel;
  const n = x => x.toLocaleString("en");
  const links = Object.entries(PARTS).map(([k, n]) => `<a href="#/method?s=${k}">${n}</a>`).join("");
  const html = `<h1>Method and sources</h1>
  <div class="doc"><nav class="toc wide-only" aria-label="On this page">${links}</nav><details class="toc only-s"><summary>On this page</summary>${links}</details><div>
  <p>This site shows where the Greek manuscripts of John read differently and which manuscripts stand behind each reading. It is a study of copying. Differences between copies carry no information about who composed the Gospel, or when.</p>

  ${h2("material")}
  <p>The basis is the initial collation for the <i>Editio Critica Maior</i> of John by D. C. Parker, B. Morrill and U. Schmid for the International Greek New Testament Project (version 1.0, 2016). The editors have a revision in progress and have not published an initial text for John. The collation cites ${c.manuscripts} manuscripts, ${c.witnesses} witnesses when later replacement leaves are counted apart: ${n(c.citations)} citations at ${n(c.units_main)} places.</p>
  ${s.corrected.length ? `<p>At ${s.corrected.length === 1 ? "one place" : `${s.corrected.length} places`} the collation lists manuscripts under a reading that the project’s own transcriptions do not have: ${s.corrected.filter((x, i, all) => all.findIndex(y => y.c === x.c && y.v === x.v) === i).map(x => `<a href="#/john/${x.c}/${x.v}">${x.c}:${x.v}</a> (${plural(x.n, "manuscript")})`).join(", ")}. They are counted here under the reading they do have, and the verse page says so.</p>` : ""}
  <p>${esc(s.selection)}</p>
  <p>Not every manuscript is covered. Most minuscules with the ordinary Byzantine text were left out by that selection, and the collation cites ${c.lectionaries} of the more than 2,500 registered lectionaries. ${esc(s.not_covered)}</p>
  <p>${esc(s.uncollated)} Details are in <a href="https://github.com/vanja-ivancevic/gospel-of-john-tc/blob/main/reports/analysis/ROBUSTNESS.md">a report</a>.</p>
  <p>The printed text is the base text of the collation: NA28, with the addition of 5:3b–4, which NA28 gives only in its apparatus. Accents come from the SBL Greek New Testament where both have the same word. Variant readings have none, as in the collation.</p>

  ${h2("written")}
  <p>Verse pages can show the verse as the first hand of ${own.order.length} manuscripts wrote it: ${own.order.join(", ")}. The words come from the transcriptions of the International Greek New Testament Project (CC BY 4.0). Spelling, short forms and punctuation stay as they are there. Letters in brackets are lost and were supplied by the editors, a dot stands under a damaged letter, and corrections are marked with the hand that made them. Line ends, running titles and signs in the margin are left out. The full words behind short forms such as <span class="gk" lang="grc">θς</span> were added for this site.</p>
  <p>The transcriptions and the collation were published apart, so each word was compared with the collation’s reading for the same hand. Of ${n(Object.values(own.total).reduce((a, b) => a + b))} words, ${n(own.total.same)} are the same. At ${n(own.total.regularised)} the collation says that it chose another form, and the manuscript’s word sounds alike or shows a small slip, such as a letter dropped or doubled, a missing final ν or a word left unfinished. ${n(own.total.damaged)} are damaged and fit as far as they can be read. The remaining ${n(own.total.different)} differ. They include larger slips of the pen, words written twice, other forms of a word, and other words that the collation counts under the one it prints. The verse page gives a reason for each, also where the collation itself looks mistaken, and <a href="https://github.com/vanja-ivancevic/gospel-of-john-tc/blob/main/reports/analysis/AS_WRITTEN.md">a report</a> lists them all. An AI model (Claude) wrote these reasons and the list of short forms after comparing the two sources. No scholar of Greek has reviewed them.</p>

  ${h2("english")}
  <p>The verse translation is the World English Bible. Its New Testament follows the later majority text, so at some variants, 3:13 for one, it translates a reading other than the Greek printed above it. Verse pages say where.</p>
  <p>The short English meanings beside Greek readings are working translations made for this site. An AI model (Claude) drafted them from the Greek, and a second pass of the same model checked them. No scholar of Greek has reviewed them. They cover the places where groups differ in wording and the well-known places, and leave out readings of only a few later copies. Words in italics are context from the verse. Use the Greek for any argument.</p>

  ${h2("measured")}
  <dl>
    <dt>Disagreement between groups</dt><dd>Take one manuscript from each of two groups. How often do they differ? The number is the expected count of such places per 100 words, averaged over the pairs of groups. Each of the four groups weighs the same, so eighty similar late copies cannot outvote ten early ones. For the whole Gospel it is ${num(g.between)}.</dd>
    <dt>Disagreement within groups</dt><dd>The same for two manuscripts of one group: ${num(g.within)}. For any two manuscripts at all it is ${num(g.all)}.</dd>
    <dt>Leading reading</dt><dd>The reading of at least ${Math.round(100 * s.divided_below)}% of a group. A group without one is divided. Where two groups lead with different readings, the groups read differently. A group counts at a place only with two or more copies there.</dd>
    <dt>Place of variation</dt><dd>A word, phrase or gap between words at which the collation compares manuscripts. Spelling differences are shown and never scored. So are the fixed phrases that open a church lesson.</dd>
    <dt>First hands</dt><dd>A manuscript counts with what its copyist first wrote. Corrections are listed apart. A lectionary can hold a verse in more than one lesson: the reading of most of its lessons counts, and where they are evenly divided it counts under none.</dd>
    <dt>Leaving a verse out</dt><dd>Counted only where the collation says a copy omits the verse. A damaged or lost page is not an omission.</dd>
    <dt>Little evidence</dt><dd>${g.n_thin} verses with three or fewer copies made by ${s.early_until}, or with a group missing.</dd>
    <dt>Intervals</dt><dd>For a verse, the range of values when manuscripts are redrawn within each group. For a chapter, the range when its verses are redrawn. A chapter is called higher or lower than the Gospel only if that holds up with all chapters compared at once. Neither covers the manuscripts that did not survive.</dd>
  </dl>

  ${h2("groups")}
  <p>Family 1 and Family 13 follow published studies. The Byzantine and Alexandrian groups are placed by a test: at places where the consensus of known Byzantine copies differs from the early Alexandrian core, which side does a manuscript take, and how often? It must have the Byzantine reading at 80% of them to be called Byzantine. Copies in between are called mixed and cast no vote. Codex Sinaiticus casts none in 1:1–8:38: Fee (1968) assigned its text there to another tradition, and in this collation too it agrees with Vaticanus far less than in the later chapters.</p>

  ${h2("numbers")}
  <dl>
    <dt>P66</dt><dd>P and a number: a papyrus.</dd>
    <dt>01, 032</dt><dd>0 and a number: a majuscule, a parchment book in capital letters. The best known also have a letter or a name, such as ℵ or Codex Sinaiticus for 01.</dd>
    <dt>33, 1582</dt><dd>A plain number: a minuscule, in the joined small letters used from the ninth century.</dd>
    <dt>L60</dt><dd>L and a number: a lectionary, a book of church lessons.</dd>
    <dt>032S</dt><dd>S: replacement leaves copied later. They count as a witness of their own.</dd>
    <dt>04 (hand C2)</dt><dd>A correction, with the collation’s letter or number for the corrector’s hand. “By the copyist” marks corrections the first hand made. The IGNTP edition dates the hands of four books: in 01, Cca, Ccb and Ccb2 to the 5th–7th century, with S1 and S2 in the workshop that made it; C2 of 03 and of 04 to about the 6th century, with C1 a contemporary of the copyist; and in 05, following Parker (1992), A to 400–440, B and C to the 5th century, D to about 450, E, F, H and J1 to 450–500. The other hands are undated.</dd>
    <dt>P75?</dt><dd>Damaged letters: the editors mark the reading as probable. One of the rebuilt maps under Checks leaves all such readings out.</dd>
  </dl>

  ${h2("dates")}
  <p>${esc(s.dates)} Every manuscript page names the source of its date, and ${s.dated} of the ${s.corpus.witnesses} witnesses have a date taken from palaeographers’ studies, library catalogues or a scribe’s note. The others have the century given in the <i>Kurzgefasste Liste</i> of the INTF, or no date.</p>

  ${h2("checks")}
  <p>The analysis stops and publishes nothing unless these hold.</p>
  <div class="scroll"><table><thead><tr><th scope="col">Check</th><th scope="col">Result</th></tr></thead><tbody>${s.checks.map(x => `<tr><td>${esc(x.name)}</td><td>${esc(x.result)}</td></tr>`).join("")}</tbody></table></div>

  ${h2("results")}
  <p>The main results are on the <a href="#/">front page</a>.</p>
  <ul class="findings">${s.more_findings.map(f => `<li>${md(f)}</li>`).join("")}</ul>
  <p>Test figures, intervals and a study of style and register are in the <a href="https://github.com/vanja-ivancevic/gospel-of-john-tc/blob/main/reports/REPORT.md">full report</a>.</p>

  ${h2("limits")}
  <ul class="findings">
    <li>Few copies are older than the fifth century, and most of those are papyri with gaps.</li>
    <li>Most dates rest on handwriting alone and can be off by decades.</li>
    <li>Manuscripts copied from one another are not independent. Test results that treat them as separate overstate the evidence, and are marked where it matters.</li>
    <li>Greek only, with one exception: verse pages note where Latin Gospel manuscripts lack a verse. Coptic, Syriac and quotations in early writers are not used.</li>
    <li>The kinds of change (word order, another word, and so on) are assigned by rule and were not checked by hand.</li>
  </ul>

  ${h2("download")}
  <p><a href="downloads/README.md">What the files contain</a>: <a href="downloads/verses.csv">verses.csv</a>, <a href="downloads/places.csv">places.csv</a>, <a href="downloads/readings.csv">readings.csv</a>, <a href="downloads/witnesses.csv">witnesses.csv</a>. The code and full reports are on <a href="https://github.com/vanja-ivancevic/gospel-of-john-tc">GitHub</a>. Because the collation is licensed for non-commercial use, so is everything derived from it here (CC BY-NC 4.0).</p>

  ${h2("cite")}
  <p>Ivancevic, V. <i>Unstable John: where the manuscripts of the Gospel disagree</i>. Version ${esc(s.version.code)}, data ${esc(s.version.data)}. https://gospel-of-john-tc.vercel.app. Cite the collation as well (Parker, Morrill and Schmid 2016, below). Each verse page has a button that copies its citation.</p>

  ${h2("sources")}
  <ul class="findings">
    <li>D. C. Parker, B. Morrill and U. Schmid, <i>An Apparatus of the Greek Manuscripts for the Editio Critica Maior of the Gospel of John</i>, 2016. <a href="https://epapers.bham.ac.uk/id/eprint/3277/">epapers.bham.ac.uk/3277</a>. © International Greek New Testament Project, CC BY-NC 2.5.</li>
    <li>IGNTP transcriptions of Greek and Latin manuscripts of John, CC BY 4.0. The Byzantine and Family 1 sets are CC BY-NC-SA.</li>
    <li>NA28: <i>Novum Testamentum Graece</i>, 28th edition, © 2012 Deutsche Bibelgesellschaft.</li>
    <li><i>The Greek New Testament: SBL Edition</i>, with MorphGNT word classes (CC BY-SA 3.0).</li>
    <li>Manuscript dates: INTF, <i>Kurzgefasste Liste</i>, through the New Testament Virtual Manuscript Room. P. Orsini and W. Clarysse, “Early New Testament Manuscripts and Their Dates”, <i>Ephemerides Theologicae Lovanienses</i> 88 (2012), 443–474. P. Orsini, <i>Studies on Greek and Coptic Majuscule Scripts and Books</i>, 2019. Digital Corpus of Literary Papyri (CC BY 3.0). Pinakes, IRHT. All dates taken from them, with page or record: <a href="https://github.com/vanja-ivancevic/gospel-of-john-tc/blob/main/data/curated/dates.csv">dates.csv</a>.</li>
    <li>Dates of correctors: the IGNTP edition of the majuscules of John, <a href="https://web.archive.org/web/20240812181710/https://itseeweb.cal.bham.ac.uk/iohannes/majuscule/transcriptions.html">introduction to the transcriptions</a>; for 05, D. C. Parker, <i>Codex Bezae</i>, 1992.</li>
    <li>A. Welsby, <i>A Textual Study of Family 1 in the Gospel of John</i>, 2014. J. Perrin, <i>Family 13 in Saint John’s Gospel</i>, 2018.</li>
    <li>Manuscripts not covered: C. Guignard on 0323, <i>Novum Testamentum</i> 57 (2015), 311–319. G. Smith on P134, <i>Journal of Biblical Literature</i> 137 (2018), 935–958. The IGNTP introduction named above, for the five majuscules left out. <a href="https://d-w-sinaidataportal01.library.ucla.edu/layers/s1tw6c">Sinai Manuscripts Data Portal</a>, for Arabic NF M 8.</li>
    <li>G. D. Fee, “Codex Sinaiticus in the Gospel of John”, <i>New Testament Studies</i> 15 (1968), 23–44.</li>
    <li>H. A. G. Houghton, D. C. Parker, P. Robinson and K. Wachtel, “The Editio Critica Maior of the Greek New Testament: Twenty Years of Digital Collaboration”, <i>Early Christianity</i> 11 (2020), 97–117. The full account of the selection: Parker, Wachtel, Morrill and Schmid, in Gurtner, Hernández and Foster (eds.), <i>Studies on the Text of the New Testament and Early Christianity</i>, 2015.</li>
    <li>B. Nongbri on the dates of P66 and P75: <i>Museum Helveticum</i> 71 (2014), 1–35, and <i>Journal of Biblical Literature</i> 135 (2016), 405–437.</li>
  </ul></div></div>`;
  return {
    title: "Method", html, keepScroll: q.has("s"), keepFocus: q.has("s"), ready() {
      const el = PARTS[q.get("s")] && document.getElementById(q.get("s"));
      if (el) { el.tabIndex = -1; el.focus({ preventScroll: true }); el.scrollIntoView(); }
    },
  };
}
