"""The words under "As written in": taken over whole from the transcriptions, and checked against the collation."""
from __future__ import annotations

import json
import re
import unicodedata

import pytest
from lxml import etree

from john_tc.config import load_config
from john_tc.ingest import written as w
from john_tc.ingest.transcriptions import T
from john_tc.validate import written as check

GAS = load_config()["dashboard"]["as_written"]


def _write(folder, body):
    (folder / "04_01.xml").write_text(f'<TEI xmlns="{T[1:-1]}"><text><body>{body}</body></text></TEI>', encoding="utf-8")
    return w.read("01", folder)


def _verse(tmp_path, inner, v="B04K1V1"):
    return _write(tmp_path, f'<pb n="247r" type="folio"/><ab n="{v}">{inner}</ab>')[1, 1][0]


def test_letters_lost_damaged_and_missing(tmp_path):
    got = _verse(tmp_path, '<w>κλ<unclear>αι</unclear><supplied reason="lacuna">οντ</supplied>α\n<lb/>ς</w><pc>·</pc>'
                 '<w>τ<gap unit="char" extent="2"/></w><gap unit="verse" extent="rest"/>')
    assert got == dict(p="f. 247r", t=["κλα\u0323ι\u0323[οντ]ας", "·", "τ[..]", dict(g="rest of the verse lost")])


def test_short_forms_keep_their_letters(tmp_path):
    got = _verse(tmp_path, '<w><abbr type="nomSac"><hi rend="overline">θς</hi></abbr></w><w>το¯</w>'
                 '<w>κ<ex>αι</ex></w><w><abbr type="num"><hi rend="overline">ιβ</hi></abbr></w>')["t"]
    assert got == [dict(t="θς", x="θεος", k="n"), dict(t="το¯", x="τον"), dict(t="κ", x="και"),
                   dict(t="ιβ", x=12, k="d")]


def test_corrections_stay_apart_from_the_first_hand(tmp_path):
    got = _verse(tmp_path, '<app><rdg type="orig" hand="firsthand"/><rdg type="corr" hand="S1"><w>ο</w></rdg></app>'
                 '<app><rdg type="orig" hand="firsthand"><w>καλ</w></rdg><rdg type="corr" hand="correctorca"/></app>'
                 '<app><rdg type="orig" hand="firsthand"><w>η</w></rdg><rdg type="corr" hand="firsthand"><w>η</w></rdg></app>')["t"]
    assert got == [dict(a=[], c=[["01S1", ["ο"]]]), dict(a=["καλ"], c=[["01Cca", []]]), "η"]
    with pytest.raises(ValueError, match="unknown hand"):
        w.siglum("01", "somebody")


def test_pages_turn_where_they_turn(tmp_path):
    got = _write(tmp_path, '<pb n="1" type="page"/><ab n="B04K1V1"><w>εν</w></ab><ab n="B04K1V2"><pb n="2" type="page"/>'
                 '<w>αρ<pb n="3" type="page"/><seg type="margin"><fw>γ</fw></seg>χη</w><pb n="4" type="page"/></ab>')
    assert got[1, 1][0]["p"] == "p. 1"
    assert got[1, 2] == [dict(p="p. 2", t=["αρχη", {"p": "p. 3", "in": True}])]


def _gaps(tmp_path, inner):
    return [t if isinstance(t, str) else t["g"] for t in _verse(tmp_path, inner)["t"]]


def test_gaps_are_worded_by_where_they_stand(tmp_path):
    word, rest = "<w>εν</w>", '<gap unit="verse" extent="rest"/>'
    assert _gaps(tmp_path, rest + word) == ["beginning of the verse lost", "εν"]
    assert _gaps(tmp_path, word + rest) == ["εν", "rest of the verse lost"]
    assert _gaps(tmp_path, word + rest + word) == ["εν", "part of the verse lost", "εν"]
    assert _gaps(tmp_path, word + '<gap reason="witnessEnd"/>') == ["εν", "the manuscript breaks off here"]


def test_neighbouring_gaps_are_one(tmp_path):
    line = '<gap unit="line" extent="1"/>'
    assert _gaps(tmp_path, "<w>εν</w>" + line * 3 + "<w>ην</w>") == ["εν", "3 lines lost", "ην"]
    assert _gaps(tmp_path, "<w>εν</w>" + line * 2 + '<gap unit="line" extent="part"/><w>ην</w>')[1] == (
        "2 lines and part of another lost")


@pytest.mark.parametrize("gap", ['<gap/>', '<gap unit="leaf" extent="1"/>', '<gap unit="line" extent="some"/>'])
def test_an_unknown_gap_stops_the_build(tmp_path, gap):
    with pytest.raises(ValueError, match="unknown kind of gap"):
        _verse(tmp_path, "<w>εν</w>" + gap)


def test_every_correcting_hand_is_kept_in_order(tmp_path):
    def rdg(hand, word, kind="corr"):
        return f'<rdg type="{kind}" hand="{hand}">' + (f"<w>{word}</w>" if word else "") + "</rdg>"
    got = _verse(tmp_path, "<w>εν</w><app>" + rdg("firsthand", "ην", "orig") + rdg("correctorca", "εστιν")
                 + rdg("correctorcb2", "ην") + "</app>")["t"][1]
    assert got == dict(a=["ην"], c=[["01Cca", ["εστιν"]], ["01Ccb2"]])          # the second restored the text


def test_no_page_is_named_for_a_verse_that_began_on_a_lost_one(tmp_path):
    verse = '<ab n="B04K{}V{}"><w>εν</w></ab>'.format
    body = '<pb n="1" type="page"/>' + verse(1, 1) + verse(1, 2) + '<ab n="B04K{}V{}"><gap unit="verse" extent="rest"/><w>ην</w></ab>'
    assert _write(tmp_path, body.format(1, 3))[1, 3][0]["p"] == "p. 1"
    assert _write(tmp_path, body.format(3, 3))[3, 3][0]["p"] is None


def _plain(text):
    s = unicodedata.normalize("NFD", text)
    return "".join(c for c in s if c.isalpha())


@pytest.mark.parametrize("ga", GAS)
def test_no_letter_is_lost_or_added(ga):
    """The letters of every verse against the source file, read here in a different way."""
    drop = "|".join(("fw", "note", "ex", "num", "seg"))
    raw = (load_config().path("transcriptions") / f"04_{ga}.xml").read_text(encoding="utf-8")
    raw = re.sub(r'<rdg type="corr"[^>]*/>|<rdg type="corr".*?</rdg>', "", raw, flags=re.S)
    source: dict = {}
    for m in re.finditer(r'<ab n="B04K(\d+)V(\d+)">(.*?)</ab>', raw, re.S):
        text = re.sub(rf"<({drop})\b[^>]*(?<!/)>.*?</\1>", "", m[3], flags=re.S)
        source.setdefault((int(m[1]), int(m[2])), []).append(_plain(re.sub(r"<[^>]*>", "", text)))

    def letters(tokens):
        return "".join(_plain(t) if isinstance(t, str) else _plain(t.get("t", "")) + letters(t.get("a", []))
                       for t in tokens)
    ours = {k: [letters(p["t"]) for p in v] for k, v in w.read(ga).items()}
    assert ours == {k: v for k, v in source.items() if any(v) or k in ours}


# ---------------------------------------------------------------- against the collation

@pytest.fixture(scope="module")
def result(store):
    return check.compare()


def test_every_difference_from_the_collation_has_a_reason(result):
    """The gate of the pipeline. A failure names each word that differs without one."""
    assert list(result["manuscripts"]) == GAS
    missing = check.unexplained(result)
    assert not missing, "\n".join(missing)


def test_the_report_lists_every_mismatch(result, tmp_path):
    text = check.write_report(result, tmp_path / "W.md").read_text(encoding="utf-8")
    for ga, m in result["manuscripts"].items():
        for d in m["differences"]:
            assert f"| {ga} | {d['ref']} | {d['written'] or '(nothing)'} |" in text
        for ref, a, b, alike in m["regularised"]:
            assert alike or f"{ref} {a} ({b})" in text
    assert "NOT EXPLAINED" not in text and "\u2014" not in text


def test_the_comparison_notices_a_wrong_word():
    own = [x for t in ["εν", "αρχη", "ην", "[λο]γος"] for x in check._own(t)]

    def kinds(*cited):
        return [k for k, _, _ in check.pair(own, [check.Cited(t, r) for t, r in cited])]
    good = [("εν", False), ("αρχη", False), ("ην", False), ("λογοσ", False)]
    assert kinds(*good) == ["same"] * 4
    assert kinds(good[0], ("τελει", False), *good[2:]).count("different") == 1
    assert kinds(good[0], ("τελει", True), *good[2:]).count("different") == 1       # r alone excuses nothing
    assert kinds(good[0], ("αρχι", False), *good[2:]).count("different") == 1
    assert kinds(good[0], ("αρχι", True), *good[2:]) == ["same", "regularised", "same", "same"]
    assert kinds(*good[:3]).count("different") == 1
    assert kinds(*good[:3], ("*γοσ", False))[-1] == "damaged"
    assert kinds(*good[:3], ("*γον", False))[-1] == "different"


def test_r_excuses_only_sounds_and_listed_slips():
    """A word of similar shape inside a regularised reading is still another word."""
    words = frozenset(["εκαθεζετο", "εκαθαρεν", "ημασ", "υμασ", "εγραψεν", "τον", "το"])

    def kind(own, cited, *others):
        (k, _, _), = check.pair(check._own(own), [check.Cited(check._pattern(cited), True, others)], words)
        return k
    assert kind("εκαθαρεν", "εκαθεζετο") == "different"
    assert kind("εκλαυσε", "εκαθεζετο") == "different"
    assert kind("ημας", "υμας") == "different"
    assert kind("το", "τον") == "different"                    # both are words of the collation
    for slip in ("εγραψε", "εγραψαιν", "εγγραψεν", "εγρψεν", "εγραγραψεν", "εγρα"):
        assert kind(slip, "εγραψεν") == "regularised", slip


def test_a_slip_that_gives_a_known_word_needs_a_reason(store):
    """Known from the collation, from MorphGNT or from the list in config.yaml."""
    words = check.vocabulary(store)
    for own, cited in (("ρημα", "ρηματα"), ("οφθαλμου", "οφθαλμους"), ("αγορα", "αγορασον"), ("γενηθη", "γεννηθη"),
                       *((x, x + "τε") for x in load_config()["validation"]["regularised"]["also_words"])):
        assert check._pattern(own) in words
        (k, _, _), = check.pair(check._own(own), [check.Cited(check._pattern(cited), True)], words)
        assert k == "different", own
    assert "βπτιζειν" not in words


def test_a_reason_is_a_known_code_or_a_sentence():
    codes = json.loads((load_config().root / check._REASONS).read_text(encoding="utf-8"))["reasons"]
    assert all(check._reason(k, codes) == v for k, v in codes.items())
    assert check._reason("The word is lost here.", codes) == "The word is lost here."
    assert [check._reason(x, codes) for x in ("", "  ", None)] == [None] * 3
    for wrong in ("slpi", "Slip", "The word is lost here", "lost."):
        with pytest.raises(ValueError, match="neither a known reason nor a full sentence"):
            check._reason(wrong, codes)


def test_an_empty_reason_fails_the_gate(result):
    row = dict(ref="1:1", written="α", collation="β", why="")
    assert check.unexplained({"stale": [], "manuscripts": {"01": {"differences": [row]}}}) == ["01 1:1: α against β"]


def test_a_word_that_fits_another_reading_better_needs_a_reason():
    def kind(own, cited, *others):
        (k, _, _), = check.pair(check._own(own), [check.Cited(cited, True, others)])
        return k
    assert kind("γεινομενης", "γενομενησ") == "regularised"
    assert kind("γεινομενης", "γενομενησ", "γινομενησ") == "different"
    assert kind("αλλα", "αλλ", "αλλα") == "different"


def test_the_collation_brings_the_other_readings_of_the_place(store):
    word, = [c for c in check.cited_words(store, "03")[21, 4, ""] if c.text == "γινομενησ"]
    assert word.regularised and "γενομενησ" in word.others and "γινομενησ" not in word.others


def test_a_reason_without_a_difference_is_noticed(result):
    assert check.unexplained({**result, "stale": ["01 1:1 α β"]}) == ["reason without a difference: 01 1:1 α β"]


# ---------------------------------------------------------------- the files of the site

@pytest.fixture(scope="module")
def files(result):
    from john_tc.site.written import files
    return files(result)


def test_a_verse_is_there_when_the_collation_says_so(files, store):
    """The page tells a lost page from a verse left out by the collation, so the two must agree."""
    omit = set(store.execute("SELECT base_ga, verse_id FROM verse_omission").fetchall())
    has = set(store.execute("""SELECT DISTINCT p.base_ga, u.verse_id FROM pick p JOIN units u USING (app_id)
                               WHERE u.app_type='main' AND p.status<>'divided'""").fetchall())
    for ga in GAS:
        ours = {}
        for name, f in files.items():
            if name.startswith(f"written/{ga}/"):
                ours |= {f"B04K{f['chapter']}V{v}": row for v, row in f["verses"].items()}
        first = {v for v, row in ours.items() if any(isinstance(t, str) or t.get("a") or "t" in t
                                                     for p in row["copies"] for t in p["t"])}
        left_out = {v for g, v in omit if g == ga}
        assert {v for g, v in has if g == ga} - left_out == first, ga
        # The rest was added by a corrector, or nothing but gaps is left of the first hand (P66 at 16:7).
        assert all(v in left_out or any("g" in t for p in ours[v]["copies"] for t in p["t"])
                   for v in set(ours) - first), ga


def test_files_are_small_and_plain(files):
    assert len(files["written/index.json"]["order"]) == len(GAS)
    sizes = [len(json.dumps(f, ensure_ascii=False, separators=(",", ":")).encode()) for f in files.values()]
    assert max(sizes) < 40_000
    assert all(d["why"] for n, f in files.items() if "verses" in f for r in f["verses"].values()
               for d in r.get("differs", []))


def test_every_source_file_grants_the_licence_the_page_names():
    for ga in GAS:
        root = etree.parse(str(load_config().path("transcriptions") / f"04_{ga}.xml")).getroot()
        assert any("creativecommons.org/licenses/by/4.0" in (p.get("target") or "") for p in root.iter(T + "ptr"))
