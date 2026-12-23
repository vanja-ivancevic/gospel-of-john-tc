import { load, esc, num } from "./core.js";
import { md } from "./overview.js";

export async function method() {
  const s = await load("summary.json"), c = s.corpus, g = s.gospel;
  const n = x => x.toLocaleString("en");
  const html = `<h1>Method and sources</h1>
  <p>This site shows where the Greek manuscripts of John read differently and which manuscripts stand behind each reading. It is a study of copying. Differences between copies carry no information about who composed the Gospel, or when.</p>

  <h2>The material</h2>
  <p>The basis is the initial collation for the <i>Editio Critica Maior</i> of John by D. C. Parker, B. Morrill and U. Schmid for the International Greek New Testament Project (version 1.0, 2016). The editors have a revision in progress and have not published an initial text for John. The collation cites ${c.manuscripts} manuscripts, ${c.witnesses} witnesses when later replacement leaves are counted apart: ${n(c.citations)} citations at ${n(c.units_main)} places.</p>
  <p>${esc(s.selection)}</p>
  <p>The printed text is the base text of the collation: NA28, with the addition of 5:3b–4, which NA28 gives only in its apparatus. Accents come from the SBL Greek New Testament where both have the same word. Variant readings have none, as in the collation.</p>
  <p>The English is the World English Bible. Its New Testament follows the later majority text, so at some variants, 1:18 for one, it translates a reading other than the Greek printed above it.</p>

  <h2>What is measured</h2>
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

  <h2>The groups</h2>
  <p>Family 1 and Family 13 follow published studies. The Byzantine and Alexandrian groups are placed by a test: at places where the consensus of known Byzantine copies differs from the early Alexandrian core, which side does a manuscript take, and how often? It must have the Byzantine reading at 80% of them to be called Byzantine. Copies in between are called mixed and cast no vote. Codex Sinaiticus casts none in 1:1–8:38: Fee (1968) assigned its text there to another tradition, and in this collation too it agrees with Vaticanus far less than in the later chapters.</p>

  <h2>Checks</h2>
  <p>The analysis stops and publishes nothing unless these hold.</p>
  <div class="scroll"><table><thead><tr><th scope="col">Check</th><th scope="col">Result</th></tr></thead><tbody>${s.checks.map(x => `<tr><td>${esc(x.name)}</td><td>${esc(x.result)}</td></tr>`).join("")}</tbody></table></div>

  <h2>Results</h2>
  <ul class="findings">${s.findings.concat(s.more_findings).map(f => `<li>${md(f)}</li>`).join("")}</ul>
  <p>Test figures, intervals and a study of style and register are in the <a href="https://github.com/vanja-ivancevic/gospel-of-john-tc/blob/main/reports/REPORT.md">full report</a>.</p>

  <h2>Limits</h2>
  <ul class="findings">
    <li>Few copies are older than the fifth century, and most of those are papyri with gaps.</li>
    <li>${esc(s.dates)}</li>
    <li>Manuscripts copied from one another are not independent. Test results that treat them as separate overstate the evidence, and are marked where it matters.</li>
    <li>Greek only, with one exception: verse pages note where Latin Gospel manuscripts lack a verse. Coptic, Syriac and quotations in early writers are not used.</li>
    <li>The kinds of change (word order, another word, and so on) are assigned by rule and were not checked by hand.</li>
  </ul>

  <h2>Download</h2>
  <p><a href="downloads/README.md">What the files contain</a>: <a href="downloads/verses.csv">verses.csv</a>, <a href="downloads/places.csv">places.csv</a>, <a href="downloads/readings.csv">readings.csv</a>, <a href="downloads/witnesses.csv">witnesses.csv</a>. The code and full reports are on <a href="https://github.com/vanja-ivancevic/gospel-of-john-tc">GitHub</a>. Because the collation is licensed for non-commercial use, so is everything derived from it here (CC BY-NC 4.0).</p>

  <h2>Sources</h2>
  <ul class="findings">
    <li>D. C. Parker, B. Morrill and U. Schmid, <i>An Apparatus of the Greek Manuscripts for the Editio Critica Maior of the Gospel of John</i>, 2016. <a href="https://epapers.bham.ac.uk/id/eprint/3277/">epapers.bham.ac.uk/3277</a>. © International Greek New Testament Project, CC BY-NC 2.5.</li>
    <li>IGNTP transcriptions of Greek and Latin manuscripts of John, CC BY 4.0. The Byzantine and Family 1 sets are CC BY-NC-SA.</li>
    <li>NA28: <i>Novum Testamentum Graece</i>, 28th edition, © 2012 Deutsche Bibelgesellschaft.</li>
    <li><i>The Greek New Testament: SBL Edition</i>, with MorphGNT word classes (CC BY-SA 3.0).</li>
    <li>Manuscript dates: INTF, <i>Kurzgefasste Liste</i>, through the New Testament Virtual Manuscript Room.</li>
    <li>A. Welsby, <i>A Textual Study of Family 1 in the Gospel of John</i>, 2014. J. Perrin, <i>Family 13 in Saint John’s Gospel</i>, 2018.</li>
    <li>G. D. Fee, “Codex Sinaiticus in the Gospel of John”, <i>New Testament Studies</i> 15 (1968), 23–44.</li>
    <li>H. A. G. Houghton, D. C. Parker, P. Robinson and K. Wachtel, “The Editio Critica Maior of the Greek New Testament: Twenty Years of Digital Collaboration”, <i>Early Christianity</i> 11 (2020), 97–117. The full account of the selection: Parker, Wachtel, Morrill and Schmid, in Gurtner, Hernández and Foster (eds.), <i>Studies on the Text of the New Testament and Early Christianity</i>, 2015.</li>
    <li>B. Nongbri on the dates of P66 and P75: <i>Museum Helveticum</i> 71 (2014), 1–35, and <i>Journal of Biblical Literature</i> 135 (2016), 405–437.</li>
  </ul>`;
  return { title: "Method", html };
}
