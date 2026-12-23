// The chart "When the Byzantine text appears": date of copying against share of Byzantine readings.
import { $$, esc, GROUPS, GROUP_NAME, dateText, ord, fullName } from "./core.js";
import { nearest } from "./tip.js";

const FROM = 200, TO = 1600, CENTURIES = Array.from({ length: 14 }, (_, i) => i + 3);
const LABEL = { P45: "P45", P66: "P66", P75: "P75", "01": "01 Sinaiticus", "03": "03 Vaticanus", "02": "02 Alexandrinus", "05": "05 Bezae",
  "019": "019 Regius", "07": "07 Basilensis", 33: "33", "038": "038 Koridethi", "032": "032 Washington", 1582: "1582" };
const DEPTH = ["fragment", "Byz", "mixed", "f13", "f1", "Alexandrian"];         // drawn last, seen first

/** Place marks inside the years they are dated to, so that none covers another. Narrow dates go first. */
function spread(points, time, share, r) {
  const done = [], gap = 2 * r + 1;
  for (const p of [...points].sort((a, b) => (a.late - a.early) - (b.late - b.early) || b.s - a.s || (a.ga < b.ga ? -1 : 1))) {
    const a = time(p.early) + r + 1.5, b = time(p.late + 1) - r - 1.5, q = share(p.s);
    const mid = a < b ? (a + b) / 2 : time((p.early + p.late + 1) / 2), tries = [mid];
    for (let d = 1; a < b && mid + d <= b; d++) tries.push(mid + d, mid - d);
    let best = mid, room = -1;
    for (const c of tries) {
      const near = Math.min(99, ...done.filter(o => Math.abs(o.q - q) < gap).map(o => Math.hypot(o.t - c, o.q - q)));
      if (near >= gap) { best = c; break; }
      if (near > room + .01) { room = near; best = c; }
    }
    done.push({ p, t: best, q });
  }
  return done;
}

/** Colour and shape both say the group. */
function shape(g, x, y, r) {
  const open = g === "mixed" || g === "fragment", at = `class="dot ${g}"${open ? "" : ` style="fill:var(--g-${g})"`}`;
  [x, y] = [x, y].map(n => +n.toFixed(1));
  if (g === "f1") { const k = r * 1.25; return `<path ${at} d="M${x} ${y - k}L${x + k} ${y}L${x} ${y + k}L${x - k} ${y}Z"/>`; }
  if (g === "f13") { const k = r * 1.2; return `<path ${at} d="M${x} ${y - k}L${x + k} ${y + k * .85}L${x - k} ${y + k * .85}Z"/>`; }
  return `<circle ${at} cx="${x}" cy="${y}" r="${open ? r - .6 : r}"/>`;
}

function draw(points, tall) {
  const W = tall ? 358 : 1040, H = tall ? 780 : 500, m = tall ? { l: 58, r: 18, t: 46, b: 10 } : { l: 58, r: 14, t: 30, b: 56 };
  const w = W - m.l - m.r, h = H - m.t - m.b, r = tall ? 4 : 5.2;
  const time = y => tall ? m.t + h * (y - FROM) / (TO - FROM) : m.l + w * (y - FROM) / (TO - FROM);
  const share = s => tall ? m.l + w * s : m.t + h * (1 - s), xy = (t, q) => tall ? [q, t] : [t, q];
  let o = "";
  for (const c of CENTURIES) {
    const a = time((c - 1) * 100), b = time(c * 100);
    if (c % 2) o += tall ? `<rect class="band" x="${m.l}" y="${a}" width="${w}" height="${b - a}"/>` : `<rect class="band" x="${a}" y="${m.t}" width="${b - a}" height="${h}"/>`;
    o += tall ? `<text x="${m.l - 8}" y="${(a + b) / 2 + 4}" text-anchor="end">${ord(c)}</text>` : `<text x="${(a + b) / 2}" y="${H - m.b + 19}" text-anchor="middle">${ord(c)}</text>`;
  }
  for (const s of [0, .2, .4, .6, .8, 1]) {
    const q = share(s);
    o += tall ? `<line class="grid" x1="${q}" x2="${q}" y1="${m.t}" y2="${m.t + h}"/><text x="${q}" y="${m.t - 8}" text-anchor="middle">${Math.round(100 * s)}%</text>`
      : `<line class="grid" x1="${m.l}" x2="${W - m.r}" y1="${q}" y2="${q}"/><text x="${m.l - 8}" y="${q + 4}" text-anchor="end">${Math.round(100 * s)}%</text>`;
  }
  o += tall ? `<text class="ttl" x="${m.l + w / 2}" y="16" text-anchor="middle">Share of Byzantine readings</text><text class="ttl" x="${m.l - 8}" y="16" text-anchor="end">Century</text>`
    : `<text class="ttl" x="6" y="14">Share of Byzantine readings</text><text class="ttl" x="${m.l + w / 2}" y="${H - 12}" text-anchor="middle">Century in which the manuscript was copied</text>`;
  const marks = spread(points, time, share, r).map(d => { const [x, y] = xy(d.t, d.q); return { ...d, x, y, href: `#/ms/${d.p.ga}` }; });
  for (const d of marks) {                              // a line for dates wider than one century
    if (d.p.late - d.p.early < 100) continue;
    const [x1, y1] = xy(time(d.p.early) + 2, d.q), [x2, y2] = xy(time(d.p.late + 1) - 2, d.q);
    o += `<line class="span" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`;
  }
  marks.sort((a, b) => DEPTH.indexOf(a.p.group) - DEPTH.indexOf(b.p.group));
  o += `<g class="hover"></g>` + marks.map(d => shape(d.p.group, d.x, d.y, r)).join("");
  // names: the first free side of right, left, above, below; no free side, no name
  const taken = marks.map(d => [d.x - r - 1, d.y - r - 1, d.x + r + 1, d.y + r + 1]);
  const hit = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
  for (const [ga, name] of Object.entries(LABEL)) {
    const i = marks.findIndex(d => d.p.ga === ga);
    if (i < 0) continue;
    const t = tall ? ga : name, wide = t.length * 7.4, { x, y } = marks[i];
    const put = [[x + r + 5, y + 4.5, "start"], [x - r - 5, y + 4.5, "end"], [x, y - r - 6, "middle"], [x, y + r + 15, "middle"]]
      .map(([a, b, c]) => { const l = c === "start" ? a : c === "end" ? a - wide : a - wide / 2; return [a, b, c, [l, b - 10, l + wide, b + 2]]; })
      .find(c => c[3][0] > m.l && c[3][2] < W - 2 && !taken.some((b, j) => j !== i && hit(b, c[3])));
    if (!put) continue;
    taken.push(put[3]);
    o += `<text class="lab" x="${put[0]}" y="${put[1]}" text-anchor="${put[2]}">${t}</text>`;
  }
  const svg = `<svg class="${tall ? "tall" : "wide"}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Date of copying against share of Byzantine readings for ${points.length} manuscripts. The page of manuscripts lists the same figures.">${o}</svg>`;
  return { svg, marks, time, tall, r };
}

export function dateChart(wits, s) {
  const all = [...wits.values()], points = all.filter(w => w.mid != null && w.placed).map(w => ({ ...w, s: w.byz / w.diag }));
  const early = points.filter(p => p.mid < s.chart.early).length, unplaced = all.filter(w => w.mid != null && !w.placed && w.mid < s.chart.unplaced).length;
  const year = points.filter(p => p.late - p.early < 10).length, half = points.filter(p => p.late - p.early >= 10 && p.late - p.early < 60).length;
  const a = wits.get("02"), wide = draw(points, false), tall = draw(points, true);
  const key = GROUPS.filter(g => points.some(p => p.group === g)).map(g => `<span><svg viewBox="-7 -7 14 14">${shape(g, 0, 0, 5.2)}</svg>${GROUP_NAME[g]}</span>`).join("");
  const html = `<p>Each mark is one manuscript, placed by when it was copied and by how often it has the Byzantine reading at places where the Byzantine and the early Alexandrian text differ.</p>
  <div class="groups shapes">${key}<span><svg class="dash" viewBox="-12 -7 24 14"><line class="span" x1="-11" x2="11" y1="0" y2="0"/></svg>date wider than a century</span></div>
  <div class="dates">${wide.svg}${tall.svg}</div>
  <p class="small quiet">${early} of the ${points.length} marks are earlier than ${s.chart.early}, and ${unplaced} more copies made before ${s.chart.unplaced} have too little text to place. ${wits.get("02").placed ? `Codex Alexandrinus (02), ${dateText(a)}, already has the Byzantine reading at ${Math.round(100 * a.byz / a.diag)}% of these places.` : ""} For the later centuries the editors left out most ordinary Byzantine copies, so those centuries look more varied here than they were.</p>
  <details><summary>How to read the dates and shares</summary><p class="small">${year} of these copies are dated to a year or a few years. ${half} more are dated by their handwriting to a quarter or half of a century, and the rest to a century or longer. A mark stands somewhere inside the years its copy is dated to and is moved a little along the time axis to keep clear of its neighbours, so small differences in time between marks mean nothing. Each manuscript’s page names the source of its date and other opinions.</p>
  <p class="small">Both sides are defined by groups of these copies, so the groups sit high and low by construction. Copies at ${Math.round(100 * s.byz_min)}% or more count as Byzantine unless a published list puts them in a family.</p></details>`;
  const ready = () => $$(".dates svg").forEach((svg, i) => {
    const c = [wide, tall][i], on = svg.querySelector(".hover");
    nearest(svg, c.marks, d => `<b>${esc(fullName(d.p))}</b><div>Copied: ${dateText(d.p)}</div><div>${GROUP_NAME[d.p.group]}</div><div>Byzantine reading at ${d.p.byz} of ${d.p.diag} places (${Math.round(100 * d.p.s)}%)</div>`, d => {
      if (!d) { on.innerHTML = ""; return; }
      const [a, b] = [c.time(d.p.early), c.time(d.p.late + 1)];
      on.innerHTML = c.tall ? `<line class="now" x1="${d.x}" x2="${d.x}" y1="${a}" y2="${b}"/>` : `<line class="now" y1="${d.y}" y2="${d.y}" x1="${a}" x2="${b}"/>`;
    });
  });
  return { html, ready };
}
