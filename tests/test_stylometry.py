"""Function-word profile: structure, invariants and the reconstruction of manuscripts."""
from __future__ import annotations

import hashlib
import re

import numpy as np
import pytest
from lxml import etree

from john_tc.analysis import stylometry as s
from john_tc.config import load_config

CFG = load_config()
SCFG = CFG["stylometry"]
needs_store = pytest.mark.skipif(not CFG.path("collation_db").exists(), reason="store not built")


@pytest.fixture(scope="module")
def res():
    if not CFG.path("collation_db").exists():
        pytest.skip("store not built")
    return s.run()


@pytest.fixture(scope="module")
def texts():
    return s.witness_texts(list(SCFG["witnesses"]))


def test_files_match_recorded_hashes():
    src = CFG.path("morphgnt")
    recorded = dict(re.findall(r"^([0-9a-f]{64})  (\S+)$", (src / "SOURCE.txt").read_text(), re.M))
    names = {f: h for h, f in recorded.items()}
    assert set(SCFG["books"].values()) <= set(names)
    for name, digest in names.items():
        assert hashlib.sha256((src / name).read_bytes()).hexdigest() == digest, name


def test_features_are_function_words_without_punctuation():
    lemmas, forms = s.function_words(), s.function_words("form")
    assert {"καί", "ὁ", "οὖν", "δέ", "ὅτι"} <= lemmas
    assert not {"Ἰησοῦς", "θεός", "λέγω", "εἰμί", "κόσμος", "μέγας"} & lemmas
    tags = set(SCFG["function_pos"])
    assert not tags & {"N-", "V-", "A-"}
    df = s.load_book("Jn", "form")
    # MorphGNT marks a movable final letter as (ν) or (ς); nothing else may be left of the layout
    assert all(ch.isalpha() or ch in "()’" for t in forms | set(df.tok) for ch in t)


def test_windows_have_one_size_and_use_every_token():
    for n in (200, 252, 549, 600):
        toks = [str(i) for i in range(n)]
        w = s.cut_windows(toks, 200)
        assert {len(x) for x in w} == {200}
        assert set().union(*w) == set(toks)
        # the overlap is shared out: no window comes close to repeating its neighbour
        shared = [len(set(a) & set(b)) for a, b in zip(w, w[1:])]
        assert not shared or max(shared) - min(shared) <= 1
    assert s.cut_windows(["a"] * 10, 200) == []


def test_john_parts_partition_the_gospel():
    df = s.load_book("Jn")
    p = s.john_parts(df, SCFG["john_discourse"])
    assert (sum(p[k].astype(int) for k in ("prologue", "farewell", "ch21", "body")) == 1).all()
    assert ((p["discourse"].astype(int) + p["narrative"]) == p["body"]).all()
    # every configured speech lies wholly in the rest of John
    assert s.in_spans(df, SCFG["john_discourse"]).sum() == p["discourse"].sum()


def test_energy_distance_properties():
    rng = np.random.default_rng(0)
    a, b = rng.normal(size=(12, 30)), rng.normal(size=(20, 30))
    assert s.energy(a, b) == pytest.approx(s.energy(b, a))
    assert s.energy(a, b + 3) > s.energy(a, b)
    within = lambda x: s.delta(x, x).sum() / (len(x) * (len(x) - 1))  # noqa: E731
    assert s.energy(a, b) == pytest.approx(2 * s.delta(a, b).mean() - within(a) - within(b))
    assert abs(np.mean([s.energy(rng.normal(size=(12, 30)), rng.normal(size=(20, 30)))
                        for _ in range(200)])) < 0.01


def test_shuffle_test_finds_a_planted_shift_and_is_seeded():
    x = np.random.default_rng(1).normal(size=(30, 10))
    x[:10] += 3
    d, member = s.delta(x, x), np.arange(30) < 10
    p = [s.shuffle_p(d, member, 199, np.random.default_rng(2)) for _ in range(2)]
    assert p[0] == p[1] == pytest.approx(1 / 200)


@needs_store
def test_base_text_words(texts):
    assert " ".join(texts["base"][1, 1]) == (
        "εν αρχη ην ο λογος και ο λογος ην προς τον θεον και θεος ην ο λογος")
    assert len(texts["base"]) == 879


@needs_store
def test_known_readings_are_rebuilt(texts):
    assert "θεος" in texts["03"][1, 18] and "υιος" in texts["35"][1, 18]
    assert all((5, 4) not in texts[w] for w in ("01", "03"))
    assert (5, 4) in texts["35"]
    assert (8, 3) in texts["05"] and (8, 3) not in texts["03"]
    # 3:20-21: the first hand of 01 drops the opening clauses of verse 21
    assert len(texts["01"][3, 21]) < len(texts["03"][3, 21])
    # leaves of 032 replaced later belong to 032S
    assert (1, 1) not in texts["032"]


@needs_store
@pytest.mark.parametrize("ga", ["03", "1"])
def test_rebuilt_text_agrees_with_the_transcription(texts, ga):
    """Word counts per verse against the independent IGNTP transcription of the manuscript."""
    path = CFG.path("transcriptions") / f"04_{ga}.xml"
    if not path.exists():
        pytest.skip("transcription not present")
    t = "{http://www.tei-c.org/ns/1.0}"
    n: dict[tuple[int, int], int] = {}
    for ab in etree.parse(str(path)).iter(t + "ab"):
        m = re.match(r"B04K(\d+)V(\d+)$", ab.get("n") or "")
        for w in ab.iter(t + "w") if m else ():
            rdg = next(w.iterancestors(t + "rdg"), None)
            if rdg is None or rdg.get("type") == "orig":
                key = (int(m[1]), int(m[2]))
                n[key] = n.get(key, 0) + 1
    shared = [v for v in texts[ga] if v in n]
    assert len(shared) > 800
    assert np.mean([len(texts[ga][v]) == n[v] for v in shared]) > 0.9


def test_short_sections_are_not_testable(res):
    assert res["testable"] == {"prologue": False, "ch21": False, "farewell": True}
    assert "chapter 21" in s._short_sections(res) and "1:1-18" in s._short_sections(res)


def test_result_structure(res):
    keep = s.function_words()
    assert set(res["features"]) <= keep and len(res["features"]) == SCFG["n_mfw"]
    sens = SCFG["sensitivity"]
    assert len(res["variants"]) == 1 + len(sens["n_function"]) + len(sens["n_all_lemmas"]) + 3
    for v in res["variants"]:
        assert 0 <= v["blocks_at_least"] <= v["n_blocks"]
        assert max(v["closer_mean"], v["closer_nearest"]) <= v["n_farewell"]
    for b in ("Jn", "Mt", "Lk"):
        assert 0 <= res["controls"]["blocks"][b]["share_p05"] <= 1
    assert 0 <= res["separability"]["auc"] <= 1
    for v in (res["starts"], *res["witness"]["register"].values()):
        assert set(v) == set(s.PAIRS)
        assert all(x["min"] <= x["mean"] <= x["max"] for x in v.values())
    assert 0 < res["p_shuffle"] <= 1


def test_witness_table(res):
    d = res["witness"]
    assert d["witnesses"] == SCFG["witnesses"]
    assert {"καί", "ὁ", "ὅτι", "οὖν", "δέ"} <= set(d["words"])
    assert d["n_verses"] <= min(d["n_verses_complete"].values())
    for v in d["words"].values():
        assert v["range"] == pytest.approx(max(v["rates"].values()) - min(v["rates"].values()))


def test_report_and_summary_come_from_the_values(res, tmp_path, monkeypatch):
    monkeypatch.setattr(s, "run", lambda *a, **k: pytest.fail("computed twice"))
    text = s.write_report(res, tmp_path / "S.md").read_text(encoding="utf-8")
    lines = s.summary_lines(res)
    assert text.startswith("# Background appendix") and 2 <= len(lines) <= 6
    assert all(ln.startswith("- ") for ln in lines)
    assert str(res["witness"]["n_verses"]) in lines[0]
    for banned in ("seam", "—", "nan", "imposter", "DSH* 30"):
        assert banned not in text + "\n".join(lines)


def test_sentences_follow_the_values(res):
    """Both branches of each generated statement can be reached."""
    c = {**res["contrast"], "farewell_narrative": 0.1, "farewell_discourse": 0.2}
    assert "does not reduce" in s._register_sentence({**res, "contrast": c})
    c["farewell_discourse"] = 0.05
    assert "removes 50%" in s._register_sentence({**res, "contrast": c})
    assert "3 stand" in s._block_sentence({**res, "contrast": {**c, "blocks_at_least": 3}})
    assert "every one" in s._block_sentence({**res, "contrast": {**c, "blocks_at_least": 0}})
    reg = {b: {"energy": e} for b, e in (("Jn", 0.1), ("Mt", 0.2), ("Lk", 0.3))}
    assert "narrowest in John" in s._control_sentence({**res, "controls": {"register": reg}})
    flat = {k: {"mean": 0.2, "min": 0.2, "max": 0.2} for k in s.PAIRS}
    wide = {k: {"mean": 0.3, "min": 0.1, "max": 0.9} for k in s.PAIRS}
    for base, word in ((wide, "wider"), (flat, "narrower")):
        d = {"witnesses": ["01", "03"], "register": {"base": base, "01": flat, "03": wide}}
        assert f"a {word} range" in s._witness_register_sentence({"n_starts": 20, "witness": d})
