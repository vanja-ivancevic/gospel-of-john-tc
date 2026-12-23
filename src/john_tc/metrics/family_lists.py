"""Single source of the published and constructed family lists.

Consumers: metrics/families.py (labels + provenance), metrics/genealogy.py and
validate/genealogy.py (clade tests and external anchors).

Sources:
- Welsby, *A Textual Study of Family 1 in the Gospel of John* (Birmingham PhD, etheses 3338; edition
  ANTF 45, De Gruyter 2014) for Family 1.
- The IGNTP "iohannes" family apparatus, for four further Family 1 manuscripts.
- Perrin, *Family 13 in Saint John's Gospel* (Birmingham PhD, etheses 4482; NTTSD 58, Brill 2018).
"""
from __future__ import annotations

# Family 1 by subgroup. 205 is not collated in this apparatus and 2886 is the manuscript formerly
# cited as 205abs. Of Welsby's 17 candidates, 131 (weak affinity) and 872 (outside the stemma) are
# not members here.
F1_SUBGROUPS = {
    "core": ["1", "1582", "565", "884", "2193"],
    "Venice": ["118", "209", "2713", "2886"],
    "catena": ["138", "357", "994", "2575"],            # apparatus list; not among Welsby's 17
    "22-subgroup": ["22", "1192", "1210", "1278", "2372"],
}
F1_APPARATUS_ONLY = F1_SUBGROUPS["catena"]
OFFICIAL_F1 = sorted(w for members in F1_SUBGROUPS.values() for w in members)
WELSBY_F1_JOHN = [w for w in OFFICIAL_F1 if w not in F1_APPARATUS_ONLY]
# The 22-subgroup belongs to the family by descent but was heavily corrected to the Byzantine text:
# in this collation it sides with the Byzantine consensus at about nine diagnostic places in ten. It
# keeps its label and casts no Family 1 vote.
F1_NON_VOTING = F1_SUBGROUPS["22-subgroup"]
F1_TEXT = [w for w in OFFICIAL_F1 if w not in F1_NON_VOTING]

OFFICIAL_F13 = ["13", "69", "124", "346", "543", "788", "826", "828", "983", "1689"]
PERRIN_F13_CORE = ["13", "346", "543", "826", "828"]

# No published John-specific list exists for this group; it is our construction from the standard
# early witnesses and carries the provenance 'manual'.
ALEXANDRIAN_CORE = ["P66", "P75", "01", "03", "019", "04", "032"]

# The benchmark a correct method must recover as exact clades.
CLADE_BENCHMARK = {"f1": F1_TEXT, "f13": OFFICIAL_F13}

# External anchors: manuscripts whose textual character in John is not in dispute.
NOT_BYZANTINE = ["05", "029", "070", "083", "33", "P45"]
CLEARLY_BYZANTINE = ["35", "18", "07", "045"]


def f1_subgroup(ga: str) -> str | None:
    return next((g for g, members in F1_SUBGROUPS.items() if ga in members), None)


def source_of(ga: str) -> tuple[str, str]:
    """(family, family_source) for the listed witnesses; ('', '') for the rest."""
    if ga in WELSBY_F1_JOHN:
        return "f1", "welsby_2014"
    if ga in F1_APPARATUS_ONLY:
        return "f1", "igntp_iohannes_apparatus"
    if ga in OFFICIAL_F13:
        return "f13", "perrin_2018"
    if ga in ALEXANDRIAN_CORE:
        return "Alexandrian", "manual"
    return "", ""
