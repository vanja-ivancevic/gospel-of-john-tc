"""Background appendix: the function-word profile of John's text.

Two questions, both about texts as they are read today:

1. Witness dependence. How far do the rates of common function words change with the manuscript one
   reads? The wording of several near-complete manuscripts is rebuilt from the collation store.
2. Register. In the printed text (MorphGNT/SBLGNT), how far do chapters 13-17 stand from the rest of
   John, and how much of that distance is shared by John's other speeches?

Distances are Burrows's Delta between fixed-size windows. Groups of windows are compared by energy
distance, 2*between - within - within, which is near 0 when two groups differ no more than windows
inside each of them do. Neighbouring windows of one book resemble each other, so shuffling windows
overstates significance; groups are therefore placed among contiguous blocks of the same length.
Distances also move with the place where the first window starts, so they are recomputed over a grid
of starts; without that, a cut displaced by one added word would pass for a difference in wording.

Run:  python -m john_tc.analysis.stylometry
"""
from __future__ import annotations

import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import duckdb
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from john_tc.config import load_config

BOOK_NAMES = {"Mt": "Matthew", "Lk": "Luke", "Jn": "John", "Ro": "Romans"}
SECTION_NAMES = {"prologue": "1:1-18", "ch21": "chapter 21", "farewell": "chapters 13-17"}
PAIRS = ("farewell_narrative", "farewell_discourse", "discourse_narrative")
_COLUMN = {"word": 4, "form": 5, "lemma": 6}   # MorphGNT columns; 3 still carries punctuation


# --- printed text ---------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _read(book: str) -> pd.DataFrame:
    cfg = load_config()
    path = cfg.path("morphgnt") / cfg["stylometry"]["books"][book]
    rows = [ln.split() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    ref = [r[0] for r in rows]
    return pd.DataFrame({"chapter": [int(r[2:4]) for r in ref], "verse": [int(r[4:6]) for r in ref],
                         "pos": [r[1] for r in rows],
                         **{k: [r[i] for r in rows] for k, i in _COLUMN.items()}})


def load_book(book: str, feature: str = "lemma") -> pd.DataFrame:
    """MorphGNT tokens of one book: chapter, verse, pos, tok (lemma or normalised form)."""
    return _read(book)[["chapter", "verse", "pos", feature]].rename(columns={feature: "tok"})


def function_words(feature: str = "lemma") -> set[str]:
    """Lemmas (or forms) most of whose tokens carry a function-word tag in the four books."""
    keep = set(load_config()["stylometry"]["function_pos"])
    df = pd.concat([load_book(b, feature) for b in BOOK_NAMES])
    share = df.pos.isin(keep).groupby(df.tok).mean()
    return set(share[share > 0.5].index)


def in_spans(df: pd.DataFrame, spans: list) -> pd.Series:
    """Mask of tokens inside any (chapter, verse, chapter, verse) span, ends included."""
    at = df.chapter * 1000 + df.verse
    out = pd.Series(False, index=df.index)
    for c1, v1, c2, v2 in spans:
        out |= at.between(c1 * 1000 + v1, c2 * 1000 + v2)
    return out


def john_parts(df: pd.DataFrame, spans: list) -> dict[str, pd.Series]:
    """Token masks: the three sections, the rest ('body'), and the body split by register."""
    p = {"prologue": (df.chapter == 1) & (df.verse <= 18), "farewell": df.chapter.between(13, 17),
         "ch21": df.chapter == 21}
    p["body"] = ~(p["prologue"] | p["farewell"] | p["ch21"])
    speech = in_spans(df, spans)
    return {**p, "discourse": p["body"] & speech, "narrative": p["body"] & ~speech}


# --- windows and distances ------------------------------------------------------------------------

def cut_windows(tokens: list[str], w: int) -> list[list[str]]:
    """The fewest windows of exactly w tokens that cover every token, spaced evenly. The surplus is
    shared among all neighbours, because one near-duplicate window would shrink the distance within
    its group."""
    if len(tokens) < w:
        return []
    n = -(-len(tokens) // w)
    starts = [i * (len(tokens) - w) // max(n - 1, 1) for i in range(n)]
    return [tokens[s:s + w] for s in starts]


class Space(NamedTuple):
    """Feature words and their scaling, fitted once on the running windows of the four books."""
    words: list[str]
    mean: np.ndarray
    sd: np.ndarray
    window: int

    def rates(self, windows: list[list[str]]) -> np.ndarray:
        counts = [Counter(w) for w in windows]
        return np.array([[c[x] / len(w) for x in self.words] for c, w in zip(counts, windows)]
                        ).reshape(len(windows), len(self.words))

    def z(self, tokens: pd.Series, start: int | None = None) -> np.ndarray:
        """Standardised rates per window; with a start, adjoining windows from there to the end."""
        t, w = tokens.tolist(), self.window
        cut = (cut_windows(t, w) if start is None
               else [t[i:i + w] for i in range(start, len(t) - w + 1, w)])
        return (self.rates(cut) - self.mean) / self.sd


def fit_space(books: dict[str, pd.DataFrame], n: int, window: int,
              allowed: set[str] | None = None) -> Space:
    """The n most frequent words (of `allowed`, if given); ties broken alphabetically."""
    counts = Counter(t for b in books.values() for t in b.tok if allowed is None or t in allowed)
    words = [w for w, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]
    space = Space(words, np.zeros(len(words)), np.ones(len(words)), window)
    x = space.rates([w for b in books.values() for w in cut_windows(b.tok.tolist(), window)])
    sd = x.std(0)
    return space._replace(mean=x.mean(0), sd=np.where(sd > 0, sd, 1.0))


def delta(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Burrows's Delta between every row of a and every row of b."""
    return cdist(a, b, "cityblock") / a.shape[1]


def energy_shuffled(d: np.ndarray, member: np.ndarray) -> np.ndarray:
    """Energy distance between members and the rest, for each row of a boolean assignment matrix."""
    s = member.astype(float)
    k = s.sum(1)
    m = d.shape[0] - k
    inside = ((s @ d) * s).sum(1)
    cross = ((s @ d) * (1 - s)).sum(1)
    outside = d.sum() - inside - 2 * cross
    return 2 * cross / (k * m) - inside / (k * (k - 1)) - outside / (m * (m - 1))


def energy(a: np.ndarray, b: np.ndarray) -> float:
    if min(len(a), len(b)) < 2:
        return float("nan")
    both = np.vstack([a, b])
    return float(energy_shuffled(delta(both, both), (np.arange(len(both)) < len(a))[None, :])[0])


def shuffle_p(d: np.ndarray, member: np.ndarray, n_perm: int, rng: np.random.Generator) -> float:
    """Share of random relabellings at least as far apart (add-one form)."""
    k = int(member.sum())
    order = rng.random((n_perm, len(member))).argsort(1)
    null = energy_shuffled(d, order < k)
    return float((1 + (null >= energy_shuffled(d, member[None, :])[0] - 1e-12).sum())
                 / (n_perm + 1))


def contiguous_blocks(z: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(energies, delta matrix, membership): every run of k windows against the rest of its book."""
    n = len(z)
    member = np.array([(np.arange(n) >= s) & (np.arange(n) < s + k) for s in range(n - k + 1)])
    d = delta(z, z)
    return energy_shuffled(d, member), d, member


# --- the register contrast ------------------------------------------------------------------------

def contrast(john: pd.DataFrame, space: Space, spans: list, start: int | None = None) -> dict:
    """Distances among chapters 13-17, John's other speeches and John's narrative."""
    z = {k: space.z(john.tok[m], start) for k, m in john_parts(john, spans).items()}
    f, disc, narr = z["farewell"], z["discourse"], z["narrative"]
    to_d, to_n = delta(f, disc), delta(f, narr)
    return {"farewell_narrative": energy(f, narr), "farewell_discourse": energy(f, disc),
            "discourse_narrative": energy(disc, narr), "farewell_body": energy(f, z["body"]),
            "closer_mean": int((to_d.mean(1) < to_n.mean(1)).sum()),
            "closer_nearest": int((to_d.min(1) < to_n.min(1)).sum()),
            "n_farewell": len(f), "n_discourse": len(disc), "n_narrative": len(narr), "z": z}


def over_starts(john: pd.DataFrame, space: Space, spans: list) -> dict[str, dict[str, float]]:
    """Mean, lowest and highest value of the three distances over evenly spaced window starts."""
    step = space.window // load_config()["stylometry"]["window_starts"]
    runs = [contrast(john, space, spans, s) for s in range(0, space.window, step)]
    return {k: {"mean": float(np.mean([x[k] for x in runs])), "min": min(x[k] for x in runs),
                "max": max(x[k] for x in runs)} for k in PAIRS}


def _variant(label: str, *, feature: str = "lemma", function: bool = True, n: int, window: int,
             spans: list) -> dict:
    """One full run of the contrast, with its place among same-length contiguous blocks."""
    books = {b: load_book(b, feature) for b in BOOK_NAMES}
    space = fit_space(books, n, window, function_words(feature) if function else None)
    c = contrast(books["Jn"], space, spans)
    z = c.pop("z")
    k = c["n_farewell"]
    blocks = np.concatenate([contiguous_blocks(x, k)[0] for x in
                             (z["body"], space.z(books["Mt"].tok), space.z(books["Lk"].tok))])
    return {"label": label, "n_words": len(space.words), "window": window, **c,
            "n_blocks": len(blocks), "block_max": float(blocks.max()),
            "blocks_at_least": int((blocks >= c["farewell_body"]).sum())}


def _controls(books: dict, space: Space, john_z: dict, k: int, rng: np.random.Generator) -> dict:
    """Matthew and Luke: speech against narrative, beside same-length blocks. And, for all three
    books, how often the shuffle test calls an ordinary contiguous block of k windows different."""
    cfg = load_config()["stylometry"]
    n_perm = cfg["block_permutations"]
    out: dict = {"register": {}, "blocks": {}}
    for b in ("Jn", "Mt", "Lk"):
        run_z = john_z["body"] if b == "Jn" else space.z(books[b].tok)
        e, d, member = contiguous_blocks(run_z, k)
        p = np.array([shuffle_p(d, m, n_perm, rng) for m in member])
        out["blocks"][b] = {"n": len(e), "median": float(np.median(e)), "max": float(e.max()),
                            "share_p05": float((p < 0.05).mean()),
                            "disjoint": len(run_z) // k}
        if b == "Jn":
            speech, rest = john_z["discourse"], john_z["narrative"]
        else:
            m = in_spans(books[b], [[c1, 0, c2, 999] for c1, c2 in cfg["discourse_chapters"][b]])
            speech, rest = space.z(books[b].tok[m]), space.z(books[b].tok[~m])
        e = contiguous_blocks(run_z, len(speech))[0]
        out["register"][b] = {"energy": energy(speech, rest), "n_speech": len(speech),
                              "n_narrative": len(rest), "block_median": float(np.median(e)),
                              "block_max": float(e.max())}
    return out


def separability(books: dict, space: Space) -> dict:
    """How well does Delta tell four printed books apart, window by window and by book halves?"""
    z = {b: space.z(df.tok) for b, df in books.items()}
    allz, lab = np.vstack(list(z.values())), np.repeat(list(z), [len(v) for v in z.values()])
    d = delta(allz, allz)
    iu = np.triu_indices(len(lab), 1)
    same = lab[iu[0]] == lab[iu[1]]
    ranks = pd.Series(d[iu]).rank().to_numpy()
    n1, n0 = int((~same).sum()), int(same.sum())
    auc = (ranks[~same].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
    np.fill_diagonal(d, np.inf)
    hit = lab[d.argmin(1)] == lab
    halves = {}
    for b, df in books.items():
        t, m = df.tok.tolist(), len(df) // 2
        halves[f"{b}_1"], halves[f"{b}_2"] = t[:m], t[m:]
    x = space.rates(list(halves.values()))
    sd = x.std(0)
    hd = delta(x / np.where(sd > 0, sd, 1), x / np.where(sd > 0, sd, 1))
    pairs: dict[str, list[float]] = {"within": [], "Mt-Lk": [], "other": []}
    names = [h[:2] for h in halves]
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            key = ("within" if names[i] == names[j] else
                   "Mt-Lk" if {names[i], names[j]} == {"Mt", "Lk"} else "other")
            pairs[key].append(float(hd[i, j]))
    return {"auc": float(auc), "nn_accuracy": float(hit.mean()),
            "nn_by_book": {b: float(hit[lab == b].mean()) for b in books},
            "halves": {k: (min(v), max(v)) for k, v in pairs.items()}}


# --- manuscripts ----------------------------------------------------------------------------------

def plain(s: str) -> str:
    """Lower case without accents, breathings, iota subscripts or elision marks."""
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return "".join(c for c in s.lower() if c.isalpha())


def lemma_lookup() -> tuple[dict[str, str], dict[str, float]]:
    """Unaccented spelling -> its most frequent lemma in the four books, and how reliably that rule
    recovers each lemma in John (the smaller of precision and recall)."""
    df = pd.concat([_read(b).assign(book=b) for b in BOOK_NAMES])
    count: dict[str, Counter] = {}
    for col in ("form", "word"):
        for s, lem in zip(df[col].map(plain), df.lemma):
            count.setdefault(s, Counter())[lem] += 1
    table = {s: min(c, key=lambda x: (-c[x], x)) for s, c in count.items()}
    jn = df[df.book == "Jn"]
    guess = jn.form.map(plain).map(table)
    ok = jn.lemma[guess == jn.lemma].value_counts()
    seen, guessed = jn.lemma.value_counts(), guess.value_counts()
    quality = {w: float(min(ok.get(w, 0) / seen[w], ok.get(w, 0) / guessed.get(w, np.inf)))
               for w in seen.index}
    return table, quality


def witness_texts(witnesses: list[str], db_path: Path | None = None) -> dict[str, dict]:
    """{'base' or siglum: {(chapter, verse): [words]}} rebuilt from the collation store.

    Word-by-word units tile each verse; a longer (overlay) reading of the witness replaces the units
    it covers. A spelling form is written as the reading it belongs to, so spelling habits do not
    count as different words. A verse is left out for a witness unless every one of its units is
    legible in the first hand.
    """
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    units = con.execute("""SELECT app_id, chapter, verse, app_from, app_to, is_overlay, lemma_text
                           FROM units WHERE app_type='main'
                           ORDER BY chapter, verse, app_from, app_to""").df()
    text = {(a, g): t for a, g, t in con.execute(
        """SELECT app_id, reading_label, first(reading_text ORDER BY reading_id) FROM readings
           WHERE status='text' GROUP BY ALL""").fetchall()}
    picks = {(w, a): (s, g, t) for w, a, s, g, t in con.execute(
        """SELECT p.base_ga, p.app_id, p.status, p.reading_group, r.reading_text
           FROM pick p JOIN readings r USING (app_id, reading_id)
           WHERE list_contains(?, p.base_ga)""", [witnesses]).fetchall()}
    con.close()

    def reading(w: str, u) -> str | None:
        status, group, own = picks.get((w, u.app_id), (None, None, None))
        if status != "text":
            return None
        t = u.lemma_text if group == "base" else text.get((u.app_id, group), own)
        return None if any(c in t for c in "⟨[<") else t

    def words(w: str, tiles: list, wide: list) -> list[str] | None:
        used = [(u, reading(w, u)) for u in wide if (w, u.app_id) in picks]
        parts, end = [], -1
        for u, t in used:
            if t is None or u.app_from <= end:
                return None
            end = u.app_to
            parts.append((u.app_from, t))
        for u in tiles:
            over = [o for o, _ in used if o.app_from <= u.app_to and u.app_from <= o.app_to]
            if over:
                if any(u.app_from < o.app_from or u.app_to > o.app_to for o in over):
                    return None
                continue
            t = reading(w, u)
            if t is None:
                return None
            parts.append((u.app_from, t))
        return [x for _, t in sorted(parts) if t != "om" for x in t.split()]

    out: dict[str, dict] = {"base": {}, **{w: {} for w in witnesses}}
    for (c, v), g in units.groupby(["chapter", "verse"]):
        rows = list(g.itertuples())
        tiles, wide = [u for u in rows if not u.is_overlay], [u for u in rows if u.is_overlay]
        out["base"][c, v] = [x for u in tiles if u.lemma_text != "om" for x in u.lemma_text.split()]
        for w in witnesses:
            got = words(w, tiles, wide)
            if got:
                out[w][c, v] = got
    return out


def witness_dependence(db_path: Path | None = None) -> dict:
    """Function-word rates and the register contrast, manuscript by manuscript, over the verses that
    are complete in all of them."""
    cfg = load_config()["stylometry"]
    names = list(cfg["witnesses"])
    texts = witness_texts(names, db_path)
    verses = sorted(set.intersection(*(set(t) for t in texts.values())))
    table, quality = lemma_lookup()
    function = function_words()
    frames = {w: pd.DataFrame([(c, v, table.get(plain(x), x)) for c, v in verses for x in t[c, v]],
                              columns=["chapter", "verse", "tok"]) for w, t in texts.items()}

    jn = _read("Jn").lemma.value_counts()
    top = sorted((w for w in jn.index if w in function), key=lambda w: (-jn[w], w))
    top = top[:cfg["witness_top_words"]]
    shown = [w for w in top if quality[w] >= cfg["witness_min_lookup"]]
    per_verse = {w: f[f.tok.isin(function)].groupby(["chapter", "verse", "tok"]).size()
                 for w, f in frames.items()}
    n_words = {w: len(f) for w, f in frames.items()}
    base = frames["base"]
    fare = base.chapter.between(13, 17)
    rate = lambda s, w: 1000 * float((s == w).mean())  # noqa: E731
    words = {}
    for w in shown:
        r = {k: rate(f.tok, w) for k, f in frames.items()}
        ms = [r[k] for k in names]
        lo, hi = min(names, key=lambda k: r[k]), max(names, key=lambda k: r[k])
        words[w] = {"base": r["base"], "rates": {k: r[k] for k in names}, "low": lo, "high": hi,
                    "range": max(ms) - min(ms), "relative": (max(ms) - min(ms)) / np.mean(ms),
                    "farewell_diff": rate(base.tok[fare], w) - rate(base.tok[~fare], w)}

    # The four printed books go through the same unaccented lookup, so every text is read alike.
    books = {b: _read(b)[["chapter", "verse", "form"]].rename(columns={"form": "tok"})
             for b in BOOK_NAMES}
    for df in books.values():
        df["tok"] = df.tok.map(plain).map(table)
    space = fit_space(books, cfg["n_mfw"], cfg["window"], function)
    return {
        "witnesses": names, "n_verses": len(verses), "n_verses_total": len(texts["base"]),
        "n_verses_complete": {w: len(texts[w]) for w in names}, "n_words": n_words,
        "words": words, "not_shown": [w for w in top if w not in shown],
        "turnover": {w: 1000 * float(per_verse[w].sub(per_verse["base"], fill_value=0).abs().sum())
                     / n_words["base"] for w in names},
        "register": {w: over_starts(f, space, cfg["john_discourse"]) for w, f in frames.items()},
    }


# --- run and report -------------------------------------------------------------------------------

def run(db_path: Path | None = None) -> dict:
    cfg = load_config()
    s, sens = cfg["stylometry"], cfg["stylometry"]["sensitivity"]
    rng = np.random.default_rng(cfg["seed"])
    spans, n, w = s["john_discourse"], s["n_mfw"], s["window"]
    books = {b: load_book(b) for b in BOOK_NAMES}
    function = function_words()
    space = fit_space(books, n, w, function)
    z = contrast(books["Jn"], space, spans)["z"]
    parts = john_parts(books["Jn"], spans)
    k = len(z["farewell"])

    both = np.vstack([z["farewell"], z["body"]])
    p_shuffle = shuffle_p(delta(both, both), np.arange(len(both)) < k,
                          cfg["stats"]["stylometry_permutations"], rng)
    disputed = s["john_discourse_disputed"]
    undisputed = [x for x in spans if x not in disputed]
    go = lambda label, **kw: _variant(label, **{"n": n, "window": w, "spans": spans, **kw})  # noqa: E731
    variants = [go(f"{n} function words (main run)"),
                *(go(f"{m} function words", n=m) for m in sens["n_function"]),
                *(go(f"{m} most frequent lemmas, content words included", n=m, function=False)
                  for m in sens["n_all_lemmas"]),
                go(f"{n} function-word forms (inflected)", feature="form"),
                go(f"{n} function words, {sens['window']}-token windows", window=sens["window"]),
                go(f"{n} function words, without "
                   + _listing([f"{a}:{b}-{d}" for a, b, _, d in disputed]), spans=undisputed)]
    tokens = {name: int(m.sum()) for name, m in parts.items()}
    return {
        "features": space.words, "n_features": len(space.words), "window": w,
        "section_tokens": tokens,
        "testable": {x: tokens[x] >= s["min_section_tokens"] for x in SECTION_NAMES},
        "contrast": variants[0], "variants": variants, "p_shuffle": p_shuffle,
        "starts": over_starts(books["Jn"], space, spans), "n_starts": s["window_starts"],
        "controls": _controls(books, space, z, k, rng),
        "separability": separability(books, space),
        "witness": witness_dependence(db_path),
    }


def _listing(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _witness_sentences(d: dict) -> list[str]:
    ranked = sorted(d["words"], key=lambda w: -d["words"][w]["relative"])
    share = lambda w: f"{d['words'][w]['relative']:.0%}"  # noqa: E731
    say = lambda w: (f"{w} runs from {d['words'][w]['rates'][d['words'][w]['low']]:.1f} "  # noqa: E731
                     f"({d['words'][w]['low']}) to "
                     f"{d['words'][w]['rates'][d['words'][w]['high']]:.1f} ({d['words'][w]['high']})")
    first = (f"Over the {d['n_verses']} verses complete in all {len(d['witnesses'])} manuscripts "
             f"compared ({', '.join(d['witnesses'])}), the rates of {len(ranked)} common function "
             f"words differ between the highest and the lowest manuscript by {share(ranked[-1])} "
             f"({ranked[-1]}) to {share(ranked[0])} ({ranked[0]}) of their mean. Per 1,000 words, "
             f"{_listing([say(w) for w in ranked[:2]])}.")
    lo, hi = min(d["turnover"], key=d["turnover"].get), max(d["turnover"], key=d["turnover"].get)
    second = (f"Counted verse by verse against the edition's base text, so that an addition in one "
              f"verse does not offset an omission in another, the function words a manuscript adds or "
              f"lacks number {d['turnover'][lo]:.0f} per 1,000 "
              f"words in {lo} and {d['turnover'][hi]:.0f} in {hi}.")
    wider = [w for w in ranked if d["words"][w]["range"] > abs(d["words"][w]["farewell_diff"])]
    third = ("The spread between manuscripts is wider than the difference between chapters 13-17 and "
             f"the other verses for {len(wider)} of the {len(ranked)} words"
             + (f" ({', '.join(wider)})." if wider else "."))
    return [first, second, third]


def _witness_register_sentence(r: dict) -> str:
    d = r["witness"]
    v = {w: x["farewell_narrative"] for w, x in d["register"].items()}
    mean = {w: v[w]["mean"] for w in d["witnesses"]}
    lo, hi = min(mean, key=mean.get), max(mean, key=mean.get)
    base = v["base"]
    wider = base["max"] - base["min"] > mean[hi] - mean[lo]
    return (f"The distance between chapters 13-17 and John's narrative, recomputed from each manuscript "
            f"over the same verses and averaged over {r['n_starts']} window starts, runs from "
            f"{mean[lo]:.3f} ({lo}) to {mean[hi]:.3f} ({hi}); the base text gives {base['mean']:.3f}. "
            f"In the base text alone, moving the window start takes the figure from {base['min']:.3f} "
            f"to {base['max']:.3f}, a {'wider' if wider else 'narrower'} range than the one between "
            "manuscripts.")


def _register_sentence(r: dict) -> str:
    c = r["contrast"]
    fn, fd, dn = c["farewell_narrative"], c["farewell_discourse"], c["discourse_narrative"]
    s = (f"In the printed text, chapters 13-17 stand {fn:.3f} from John's narrative and {fd:.3f} from "
         f"John's other speeches (energy distance, {r['n_features']} function words); those speeches "
         f"stand {dn:.3f} from the narrative. ")
    if fn <= 0 or fd >= fn:
        return s + "Comparing speech with speech does not reduce the distance."
    s += f"Comparing speech with speech removes {1 - max(fd, 0) / fn:.0%} of the distance"
    return s + ("." if fd <= 0 else "; the cause of the remainder is not identified.")


def _short_sections(r: dict) -> str:
    short = [f"{SECTION_NAMES[x]} ({r['section_tokens'][x]:,} words)"
             for x, ok in r["testable"].items() if not ok]
    return f"Not testable, too short: {_listing(short)}." if short else ""


def _control_sentence(r: dict) -> str:
    reg = r["controls"]["register"]
    jn, others = reg["Jn"]["energy"], {b: reg[b]["energy"] for b in ("Mt", "Lk")}
    s = (f"Speech and narrative differ by {jn:.3f} in John (chapters 13-17 left out), "
         f"{others['Mt']:.3f} in Matthew and {others['Lk']:.3f} in Luke. ")
    if jn > max(others.values()):
        s += "The split is widest in John. "
    elif jn < min(others.values()):
        s += "The split is narrowest in John. "
    else:
        s += "John lies between the other two. "
    return s + ("The speech chapters of Matthew and Luke are taken whole and keep some narrative, which "
                "narrows their figures, so the comparison between books is approximate.")


def _block_sentence(r: dict) -> str:
    c = r["contrast"]
    s = (f"Against all the rest of John the distance of chapters 13-17 is {c['farewell_body']:.3f}. ")
    if c["blocks_at_least"] == 0:
        s += (f"It exceeds that of every one of the {c['n_blocks']} contiguous blocks of the same "
              f"length in the rest of John, Matthew and Luke (largest {c['block_max']:.3f}).")
    else:
        s += (f"Of the {c['n_blocks']} contiguous blocks of the same length in the rest of John, "
              f"Matthew and Luke, {c['blocks_at_least']} stand at least as far from their own book "
              f"(largest {c['block_max']:.3f}).")
    return s


def summary_lines(result: dict) -> list[str]:
    return [
        *(f"- {s}" for s in _witness_sentences(result["witness"])),
        f"- {_witness_register_sentence(result)}",
        f"- {_register_sentence(result)}",
        f"- {_short_sections(result)} These figures describe wording and register. "
        "They carry no information about who wrote a passage or when.".replace("  ", " "),
    ]


def write_report(result: dict | None = None, path: Path | None = None) -> Path:
    cfg = load_config()
    r = run() if result is None else result
    path = path or cfg.path("reports") / "analysis" / "STYLOMETRY.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    d, c, sep, ctl = r["witness"], r["contrast"], r["separability"], r["controls"]
    names, tok = d["witnesses"], r["section_tokens"]
    reg = {w: v["farewell_narrative"]["mean"] for w, v in d["register"].items()}
    span = lambda k: f"{r['starts'][k]['min']:.3f} to {r['starts'][k]['max']:.3f}"  # noqa: E731
    not_shown = (f" {_listing(d['not_shown'])} {'is' if len(d['not_shown']) == 1 else 'are'} left out "
                 "because unaccented spelling does not identify "
                 f"{'it' if len(d['not_shown']) == 1 else 'them'} reliably." if d["not_shown"] else "")
    over = [BOOK_NAMES[b] for b, v in ctl["blocks"].items() if v["share_p05"] > 0.05]
    if over:
        shuffle = (f"The test calls more than 5% of ordinary blocks different in {_listing(over)}, so "
                   "its p-value is too small to be read as a significance level. Books vary from "
                   "stretch to stretch, and neighbouring windows resemble each other.")
    else:
        shuffle = "The test calls no more than 5% of ordinary blocks different in any of the books."

    L = ["# Background appendix: function-word profile of the printed text", "",
         "This appendix describes wording. It asks how far function-word rates depend on the manuscript "
         "read, and how speech and narrative differ inside John. It makes no statement about who wrote "
         "a passage or when.", "",
         "## How much the profile depends on the manuscript", "",
         *(s + "\n" for s in (*_witness_sentences(d), _witness_register_sentence(r))),
         "Occurrences per 1,000 words. 'Range' is the highest minus the lowest manuscript, also as a "
         "share of their mean. The last column is the rate in chapters 13-17 minus the rate in the other "
         "verses compared, in the edition's base text.", "",
         "| word | base text | " + " | ".join(names) + " | range | share | 13-17 minus rest |",
         "|--|" + "--:|" * (len(names) + 4)]
    for w, v in d["words"].items():
        L.append(f"| {w} | {v['base']:.1f} | " + " | ".join(f"{v['rates'][k]:.1f}" for k in names)
                 + f" | {v['range']:.1f} | {v['relative']:.0%} | {v['farewell_diff']:+.1f} |")
    L += ["", "| | base text | " + " | ".join(names) + " |", "|--|" + "--:|" * (len(names) + 1),
          "| words in the verses compared | " + " | ".join(
              f"{d['n_words'][k]:,}" for k in ("base", *names)) + " |",
          "| function words added or missing against the base, per 1,000 words | 0 | " + " | ".join(
              f"{d['turnover'][k]:.1f}" for k in names) + " |",
          "| distance of chapters 13-17 from John's narrative, mean over window starts | " + " | ".join(
              f"{reg[k]:.3f}" for k in ("base", *names)) + " |",
          "| verses complete in the manuscript | | " + " | ".join(
              str(d["n_verses_complete"][k]) for k in names) + " |", "",
          "The wording of each manuscript is its first hand, rebuilt from the collation. Longer omissions "
          "and rewordings replace the words they cover, and a spelling form counts as the word it spells. "
          f"The comparison uses the {d['n_verses']} of {d['n_verses_total']} verses that are complete in "
          "every manuscript listed, so lost pages, supplementary leaves and verses that any of them omits "
          "whole play no part. Words are "
          "identified from unaccented spelling through the most frequent lemma of that spelling in "
          "MorphGNT." + not_shown, "",
          "## Speech and narrative in the printed text", "", _register_sentence(r), "",
          f"Of the {c['n_farewell']} windows of chapters 13-17, {c['closer_mean']} are closer on average "
          f"to the other speeches than to the narrative; by single nearest window the count is "
          f"{c['closer_nearest']}.", "", _block_sentence(r), "",
          f"| comparison | windows | distance | over {r['n_starts']} window starts |",
          "|--|--:|--:|--:|",
          f"| chapters 13-17 and narrative | {c['n_farewell']} and {c['n_narrative']} | "
          f"{c['farewell_narrative']:.3f} | {span('farewell_narrative')} |",
          f"| chapters 13-17 and other speeches | {c['n_farewell']} and {c['n_discourse']} | "
          f"{c['farewell_discourse']:.3f} | {span('farewell_discourse')} |",
          f"| other speeches and narrative | {c['n_discourse']} and {c['n_narrative']} | "
          f"{c['discourse_narrative']:.3f} | {span('discourse_narrative')} |", "",
          f"{_short_sections(r)} The rest of John has {tok['body']:,} words, {tok['discourse']:,} of them "
          f"in the speeches listed in the config, and chapters 13-17 have {tok['farewell']:,}. The list "
          "of speeches is this project's own working list, and it joins passages that are not adjacent.",
          "", "### Matthew and Luke for comparison", "", _control_sentence(r), "",
          "| book | speech and narrative windows | distance | median block | largest block |",
          "|--|--:|--:|--:|--:|"]
    for b, v in ctl["register"].items():
        L.append(f"| {BOOK_NAMES[b]} | {v['n_speech']} and {v['n_narrative']} | {v['energy']:.3f} | "
                 f"{v['block_median']:.3f} | {v['block_max']:.3f} |")
    L += ["", "Blocks are contiguous stretches of the same book with as many windows as its speech, each "
          "measured against the rest of the book. The rest of John is read as one run, so some blocks cross "
          "the place of chapters 13-17.", "",
          "### Other settings", "",
          "Each row reruns the comparison. 'Blocks' counts the same-length contiguous blocks of John, "
          "Matthew and Luke that stand at least as far from their book as chapters 13-17 do from the rest "
          "of John.", "",
          "| features | 13-17 and narrative | 13-17 and speeches | speeches and narrative "
          "| 13-17 and rest | blocks | closer to speeches (mean, nearest) |", "|--|--:|--:|--:|--:|--:|--:|"]
    for v in r["variants"]:
        L.append(f"| {v['label']} | {v['farewell_narrative']:.3f} | {v['farewell_discourse']:.3f} | "
                 f"{v['discourse_narrative']:.3f} | {v['farewell_body']:.3f} | "
                 f"{v['blocks_at_least']} of {v['n_blocks']} | "
                 f"{v['closer_mean']}, {v['closer_nearest']} of {v['n_farewell']} |")
    nn = sep["nn_by_book"]
    h = sep["halves"]
    overlap = h["Mt-Lk"][0] <= h["within"][1]
    apart = h["other"][0] > h["within"][1]
    L += ["", "## What the method can and cannot do", "",
          f"- **Features.** The {r['n_features']} most frequent function words of Matthew, Luke, John and "
          "Romans in MorphGNT/SBLGNT: words whose tokens are mostly articles, pronouns, conjunctions, "
          "prepositions, adverbs or particles. Personal pronouns are included and are themselves strong "
          "markers of speech.",
          f"- **Windows.** {r['window']} words each, the fewest that cover the passage, evenly spaced. "
          "Neighbours share the few words needed to use every word at one window size. Where a range over "
          "window starts is given, adjoining windows are cut from each start and the remainder is dropped.",
          "- **Distance.** Mean absolute difference of standardised rates (Burrows 2002) between windows, "
          "combined as twice the distance between groups minus the distance within each (energy distance, "
          "Székely and Rizzo 2013). Zero means that the groups differ no more than their own windows do.",
          f"- **Shuffle test.** Shuffling windows between chapters 13-17 and the rest of John gives "
          f"p = {r['p_shuffle']:.4f}. The same test on ordinary contiguous blocks of {c['n_farewell']} "
          "windows gives p < 0.05 for " + _listing(
              [f"{ctl['blocks'][b]['share_p05']:.0%} of {ctl['blocks'][b]['n']} blocks in "
               f"{'the rest of John' if b == 'Jn' else BOOK_NAMES[b]}" for b in ("Jn", "Mt", "Lk")])
          + f". {shuffle} The blocks overlap: the rest of John holds only "
          f"{ctl['blocks']['Jn']['disjoint']} that do not.",
          f"- **Telling books apart.** At {r['window']} words a pair of windows from different books is "
          f"farther apart than a pair from one book {sep['auc']:.0%} of the time (50% is chance). The "
          f"nearest window comes from the same book for {_listing([f'{v:.0%} in {BOOK_NAMES[b]}' for b, v in nn.items()])}. "
          f"Between halves of books the distance is {h['within'][0]:.2f} to {h['within'][1]:.2f} within a "
          f"book, {h['Mt-Lk'][0]:.2f} to {h['Mt-Lk'][1]:.2f} between Matthew and Luke, and "
          f"{h['other'][0]:.2f} to {h['other'][1]:.2f} for the other pairs of books. "
          + ("Matthew and Luke, which share Synoptic material, are not separated even at that length"
             if overlap else "Matthew and Luke are separated at that length")
          + ("; the other pairs are." if apart else "; the other pairs overlap with the within-book range too."),
          "- **Length.** Eder (2015) recommends about 5,000 running words per sample. Eder (2017) finds "
          "that fewer than 2,000 can suffice for texts with a clear authorial signal and that others need "
          f"much more. Windows of {r['window']} words are {5000 / r['window']:.0f} times shorter than the "
          "2015 figure, so they support comparisons of groups of windows and no attribution.",
          "- **Input.** The register comparison reads SBLGNT, a single edited text. Only the first section "
          "uses manuscript evidence.", "",
          "## References", "",
          "- Burrows, J. (2002). 'Delta': a measure of stylistic difference and a guide to likely "
          "authorship. *Literary and Linguistic Computing* 17(3), 267-287. doi:10.1093/llc/17.3.267",
          "- Eder, M. (2015). Does size matter? Authorship attribution, small samples, big problem. "
          "*Digital Scholarship in the Humanities* 30(2), 167-182. doi:10.1093/llc/fqt066",
          "- Eder, M. (2017). Short samples in authorship attribution: a new approach. *Digital Humanities "
          "2017*, conference abstract 341.",
          "- Székely, G. J., and Rizzo, M. L. (2013). Energy statistics: a class of statistics based on "
          "distances. *Journal of Statistical Planning and Inference* 143(8), 1249-1272. "
          "doi:10.1016/j.jspi.2013.03.018",
          "- Tauber, J. K., ed. (2017). *MorphGNT: SBLGNT Edition*. Version 6.12. "
          "doi:10.5281/zenodo.376200. SBLGNT text under the SBLGNT licence, morphology and lemmas "
          "CC BY-SA 3.0.", ""]
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def main() -> None:
    r = run()
    print("\n".join(summary_lines(r)))
    print("Report:", write_report(r))


if __name__ == "__main__":
    main()
