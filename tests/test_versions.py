"""Old Latin verse presence: the omission rules on small TEI cases, then known omissions."""
from __future__ import annotations

import pytest

from john_tc.config import load_config
from john_tc.ingest.versions import latin_presence, latin_witnesses

FOLDER = load_config().path("latin")
needs_data = pytest.mark.skipif(not FOLDER.exists(), reason="Latin transcriptions not present")

BEFORE = '<ab n="B04K5V3"><w>aquae</w><w>motum</w></ab>'
AFTER = '<ab n="B04K5V5"><w>erat</w><w>autem</w></ab>'
OM = '<ab n="B04K5V4"><w>OM</w></ab>'
CORRECTOR_ONLY = ('<ab n="B04K5V4"><app><rdg type="orig" hand="firsthand"/>'
                  '<rdg type="corr" hand="{hand}"><w>angelus</w></rdg></app></ab>')


def _read(tmp_path, body: str, origin: str = "<origDate>Fifth century</origDate>"):
    (tmp_path / "x.xml").write_text(f"""<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader>
        <msDesc><msIdentifier><msName>Codex  Fictus</msName>
        <altIdentifier type="Vetus_Latina"><idno>99</idno></altIdentifier></msIdentifier>
        {origin}</msDesc></teiHeader><text><body>{body}</body></text></TEI>""", encoding="utf-8")
    df = latin_presence(tmp_path)
    assert set(df.siglum) <= {"VL 99"}
    return {r.verse_id: (r.state, r.supplied_by_corrector) for r in df.itertuples()}


@pytest.mark.parametrize("middle, expected", [
    (OM, ("lacks", False)),
    (CORRECTOR_ONLY.format(hand="corrector"), ("lacks", True)),
    # the copyist's own correction is first-hand text
    (CORRECTOR_ONLY.format(hand="firsthand"), ("has", False)),
    ('<ab n="B04K5V4"><gap reason="lacuna"/><w>ange<gap reason="lacuna"/></w></ab>',
     ("has", False)),
    ('<ab n="B04K5V4"><w><supplied reason="illegible" source="Abbott">angelus</supplied></w></ab>',
     ("has", False)),
    ('<ab n="B04K5V4"><w><supplied reason="unspecified">angelus</supplied></w></ab>', None),
    ('<ab n="B04K5V4"><w><supplied reason="illegible" source="GasquetConjecture">angelus'
     '</supplied></w></ab>', None),
    ('<ab n="B04K5V4"><gap reason="lacuna"/></ab>', None),
    ('<ab n="B04K5V4"><w>OM</w><gap reason="lacuna"/></ab>', None),
    ('<ab n="B04K5V4"><note>omitted?</note><fw><w>secundum</w></fw></ab>', None),
    ("", None),                                       # no <ab>: a lost page or a skipped verse
    ('<gap reason="lacuna"/>', None),
])
def test_state_of_the_middle_verse(tmp_path, middle, expected):
    states = _read(tmp_path, BEFORE + middle + AFTER)
    assert states.pop("B04K5V4", None) == expected
    assert states == {"B04K5V3": ("has", False), "B04K5V5": ("has", False)}


@pytest.mark.parametrize("body", [
    BEFORE.replace("</ab>", '<gap reason="lacuna"/></ab>') + OM + AFTER,
    BEFORE + OM + AFTER.replace("<w>erat", '<gap reason="lacuna"/><w>erat'),
    OM + AFTER,                                       # nothing survives before it
    BEFORE + OM + AFTER.replace("V5", "V9"),          # seam between two lessons
])
def test_omission_needs_surviving_text_of_both_neighbours(tmp_path, body):
    assert "B04K5V4" not in _read(tmp_path, body)


def test_displaced_verse_is_not_lacking(tmp_path):
    moved = '<ab n="B04K5V4"><w>angelus</w></ab>'
    assert _read(tmp_path, BEFORE + OM + AFTER + moved)["B04K5V4"] == ("has", False)


def test_verse_number_inside_the_previous_verse(tmp_path):
    states = _read(tmp_path, '<ab n="B04K6V56"><w>ipso</w><w>|57|</w><w>quomodo</w></ab>')
    assert set(states) == {"B04K6V56", "B04K6V57"}


def test_canon_table_note_overrides_a_wrong_number(tmp_path):
    states = _read(tmp_path, '<ab n="B04K7V54"><note type="canonRef">John 8:54</note><w>si</w></ab>')
    assert set(states) == {"B04K8V54"}
    assert latin_witnesses(tmp_path)[0]["canon_table"] is True


def test_header_values_are_never_invented(tmp_path):
    _read(tmp_path, BEFORE, origin="<origDate>Unknown</origDate>")
    assert latin_witnesses(tmp_path) == [{"siglum": "VL 99", "name": "Codex Fictus", "letter": None, "date": None,
                                          "contents": None, "canon_table": False}]


@pytest.fixture(scope="module")
def presence():
    return latin_presence()


@needs_data
@pytest.mark.parametrize("verse, lacking, n_has", [
    ("B04K5V4", {"VL 5", "VL 10", "VL 11", "VL 11A", "VL 13"}, 17),
    ("B04K8V3", {"VL 3", "VL 10", "VL 11", "VL 13", "VL 27"}, 16),
])
def test_known_omissions(presence, verse, lacking, n_has):
    rows = presence[presence.verse_id == verse]
    assert set(rows[rows.state == "lacks"].siglum) == lacking
    assert (rows.state == "has").sum() == n_has


@needs_data
def test_rehdigeranus_has_the_adulteress_only_from_a_corrector(presence):
    rows = presence[(presence.verse_id == "B04K8V3") & presence.supplied_by_corrector]
    assert list(rows.siglum) == ["VL 11"]


@needs_data
def test_lost_leaves_are_not_omissions(presence):
    """VL 4 lost the two leaves that held 7:44-8:12, so it says nothing about 8:3."""
    assert presence[(presence.siglum == "VL 4") & (presence.verse_id == "B04K8V3")].empty


@needs_data
def test_one_row_per_manuscript_and_verse(presence):
    assert not presence.duplicated(["verse_id", "siglum"]).any()
    assert len(latin_witnesses()) == presence.siglum.nunique() == 37
