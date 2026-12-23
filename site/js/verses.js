import { $, load, num, verseHref, table, plural, own, setQuery } from "./core.js";

const FILTERS = {
  all: ["All verses", () => true],
  omit: ["Left out by some manuscripts", v => v.omit > 0],
  split: ["Groups read differently", v => v.split > 0],
  thin: ["Little evidence", v => !!v.thin],
  note: ["With a note", v => v.note],
};

export async function verses(q) {
  const list = await load("verses.json");
  const f = own(FILTERS, q.get("show")) ? q.get("show") : "all";
  const html = `<h1>Verses</h1>
  <p>Every verse of John with its numbers. Select a column heading to sort.</p>
  <div class="ctl"><label>Show <select id="f">${Object.entries(FILTERS).map(([k, [n]]) => `<option value="${k}"${k === f ? " selected" : ""}>${n}</option>`).join("")}</select></label><span id="count" class="quiet" role="status"></span></div>
  <div id="t"></div>
  <p class="small quiet">“Between groups” and “within groups” are differences per 100 words between two manuscripts. Very short verses swing widely, which the interval shows. “Places split” counts the places where groups lead with different readings. * Little evidence: three or fewer copies made by 500, or a group without text.</p>`;
  return {
    title: "Verses", html, ready() {
      const V = ["Verse"], order = { omit: ["Verse", "Leave it out", "Have it", "Early copies"], split: ["Verse", "Places split"] };
      const every = [
        { h: "Verse", get: v => v.c * 1000 + v.v, cell: v => `<a href="${verseHref(v.c, v.v)}">${v.c}:${v.v}</a>` },
        { h: "Between groups", n: 1, first: 1, get: v => v.d, cell: v => num(v.d) },
        { h: "95% interval", n: 1, first: 1, s: 1, get: v => v.hi, cell: v => `${num(v.lo)}–${num(v.hi)}` },
        { h: "Within groups", n: 1, first: 1, s: 1, get: v => v.wd, cell: v => num(v.wd) },
        { h: "Places split", n: 1, first: 1, get: v => v.split, cell: v => v.split },
        { h: "Words", n: 1, first: 1, s: 1, get: v => v.words, cell: v => v.words },
        { h: "Have it", n: 1, first: 1, get: v => v.text, cell: v => v.text },
        { h: "Leave it out", n: 1, first: 1, get: v => v.omit, cell: v => v.omit },
        { h: "Early copies", n: 1, get: v => v.early, cell: v => v.thin ? `${v.early} *` : v.early },
      ];
      const draw = (k, at) => {                        // the filter brings its own column forward and sorts by it
        const lead = order[k] ?? V, cols = [...lead.map(h => ({ ...every.find(c => c.h === h), s: 0 })), ...every.filter(c => !lead.includes(c.h))];
        const rows = list.filter(FILTERS[k][1]);
        table($("#t"), { cols, rows, q: at, sort: order[k] ? 1 : 0 });
        $("#count").textContent = plural(rows.length, "verse");
      };
      $("#f").onchange = e => {
        setQuery({ show: e.target.value === "all" ? null : e.target.value, sort: null, all: null });
        draw(e.target.value);
      };
      draw(f, q);
    },
  };
}
