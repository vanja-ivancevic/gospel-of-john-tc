// The places where the difference matters most, one row each, with their meaning in English.
import { $, load, esc, plural, GROUPS, grp, verseHref, own, setQuery, gloss, SENSE } from "./core.js";

/** Do any two groups lead with wordings that differ in sense? `by` gives each leading reading's kind of change. */
const senses = (r, groups = GROUPS) => !r.same && groups.some(g => SENSE.has(r.by?.[g]));
const differ = (r, a, b) => r.lead[a] != null && r.lead[b] != null && r.lead[a] !== r.lead[b];
const FILTERS = {
  known: ["Well known", r => r.title, "An editorial selection. Each has a note on its verse page."],
  wording: ["Groups differ in wording", r => r.k === "split" && senses(r), "Another word, words added, words left out or a phrase rewritten. Word order, small words and forms of the same word are left aside."],
  later: ["Byzantine against Alexandrian wording", r => differ(r, "Byz", "Alexandrian") && senses(r, ["Byz", "Alexandrian"]), "Where most Byzantine copies word the text differently from most early Alexandrian ones."],
  editions: ["Modern editions differ", r => "sbl" in r, "Where NA28 and the SBL Greek New Testament print different words."],
  against: ["All groups against the printed text", r => r.k === "edition", "Where the leading reading of every group differs from the text the editors print."],
  all: ["All listed places", () => true, "Every place where groups lead with different readings, are divided, or agree against the printed text, and every place with a note."],
};
const LIMIT = 60;

export async function places(q) {
  const [list, s] = await Promise.all([load("places.json"), load("summary.json")]);
  const show = own(FILTERS, q.get("show")) ? q.get("show") : "known", ch = +q.get("c") || 0;
  const count = (k, c) => list.filter(r => FILTERS[k][1](r) && (!c || r.c === c)).length;
  const html = `<h1>Places</h1>
  <p>Where the manuscripts differ in a way that matters, with the meaning in English. Select a verse to see every manuscript behind each reading.</p>
  <div class="ctl"><label>Show <select id="f">${Object.entries(FILTERS).map(([k, [n]]) => `<option value="${k}"${k === show ? " selected" : ""}>${n} (${count(k)})</option>`).join("")}</select></label>
    <label>Chapter <select id="c"><option value="">All</option>${s.chapters.map(x => `<option${x.c === ch ? " selected" : ""}>${x.c}</option>`).join("")}</select></label><span id="count" class="quiet" role="status"></span></div>
  <p class="small quiet" id="about"></p>
  <div id="t"></div>
  <p class="small quiet">The English is this project’s own working translation, made with an AI model and not yet reviewed by a scholar of Greek. Words in italics are context. <a href="#/method?s=english">More</a></p>`;
  const side = (r, t, g, n, code, printed) => `<div class="side"><div class="small quiet">${printed ? "Printed" : "Main other reading"} · ${printed && r.exact < n ? `${r.exact} of ${r.n} exactly so, ${n - r.exact} with changes or damage inside the phrase` : `${n} of ${r.n}`}${printed ? "" : prints(r, t)}</div>
    <div><span class="gk" lang="grc">${esc(t)}</span>${t ? "" : `<i>${r.t ? "left out" : "no word here"}</i>`}${gloss(g)}</div>
    <div class="by">${GROUPS.filter(x => r.lead[x] === code).map(grp).join(" ")}</div></div>`;
  const prints = (r, t) => $("#f").value === "editions" && "sbl" in r && r.sbl === t ? " · SBL edition" : "";
  const more = r => r.more ? `<div class="more small"><span class="quiet">Also:</span> ${r.more.map(x => `${x.t ? `<span class="gk" lang="grc">${esc(x.t)}</span>` : `<i>${r.t ? "left out" : "no word here"}</i>`}${x.g ? ` ${gloss(x.g)}` : ""} <span class="quiet">${x.n} of ${r.n}${prints(r, x.t)}</span> ${x.groups.map(grp).join(" ")}`).join("; ")}</div>` : "";
  const row = r => `<li><div class="where"><a href="${verseHref(r.c, r.v, r.u)}">${r.c}:${r.v}</a>${r.title ? `<b>${esc(r.title)}</b>` : ""}</div>${side(r, r.t, r.g, r.nb, 0, true)}${side(r, r.o, r.go, r.no, 1, false)}${more(r)}</li>`;
  return {
    title: "Places", html, ready() {
      let all = q.has("all");
      const draw = () => {
        const k = $("#f").value, c = +$("#c").value, rows = list.filter(r => FILTERS[k][1](r) && (!c || r.c === c));
        const part = all ? rows : rows.slice(0, LIMIT);
        $("#about").textContent = FILTERS[k][2];
        $("#count").textContent = plural(rows.length, "place");
        $("#t").innerHTML = rows.length ? `<ol class="places">${part.map(row).join("")}</ol>${part.length < rows.length ? `<p><button class="btn" type="button" id="more">Show all ${rows.length}</button></p>` : ""}` : `<p class="quiet">Nothing matches.</p>`;
        if ($("#more")) $("#more").onclick = () => { all = true; setQuery({ all: 1 }); draw(); };
      };
      $("#f").onchange = $("#c").onchange = () => {
        all = false;
        setQuery({ show: $("#f").value === "known" ? null : $("#f").value, c: $("#c").value, all: null });
        draw();
      };
      draw();
    },
  };
}
