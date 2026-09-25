"""Manuscript family membership — the single source of truth for every list used anywhere.

Labelled families are ASSERTED from published scholarship (provenance is tracked alongside in
`witness_metadata.family_source`); the clade-test cores below are verified subsets of those
lists, defined here so the gate and the labels can never drift apart.

Family scholarship credited:
  - Family 1 in John: the IGNTP "iohannes" family collation (itseeweb.cal.bham.ac.uk/iohannes/);
    Welsby, *A Textual Study of Family 1 in the Gospel of John* (ANTF 45, De Gruyter 2014;
    open-access Birmingham PhD, etheses 3338) refines the core to 1+1582 and 565+884+2193.
  - Family 13 in John: Perrin, *Family 13 in St John's Gospel* (NTTSD 58, Brill 2018) — the list
    below matches his continuous-text membership for John exactly.
"""
from __future__ import annotations

# Family 1. Two published John-specific sources, of different strictness, reconciled here:
#   - Welsby, *A Textual Study of Family 1 in the Gospel of John* (Birmingham PhD 2011; IGNTP
#     apparatus edition 2013, issued as ANTF 45, De Gruyter 2014) accepts 15 members in John:
#     1, 22, 118, 205, 205abs(=2886), 209, 565, 884, 1192, 1210, 1278, 1582, 2193, 2372, 2713
#     (131 has only weak affinity in John; 872 none).
#   - The IGNTP "iohannes" family apparatus additionally lists associates that Welsby's
#     John-specific study does not confirm: 138, 357, 994, 2575.
# 205 carries no attestation in our ECM apparatus set, so naming it would assert a member that
# cannot vote; the other 14 Welsby members are all collated.
WELSBY_F1_JOHN = ["1", "22", "118", "205", "2886", "209", "565", "884", "1192", "1210",
                  "1278", "1582", "2193", "2372", "2713"]
F1_APPARATUS_ONLY = ["138", "357", "994", "2575"]
# The labelling list = Welsby's collated members + the apparatus-only associates.
OFFICIAL_F1 = sorted(set(WELSBY_F1_JOHN) | set(F1_APPARATUS_ONLY) - {"205"})
# Family 13: matches Perrin 2018 (NTTSD 58; thesis 2012) continuous-text membership for John
# exactly (13, 69, 124, 346, 543, 788, 826, 828, 983, 1689); his TIGHT core is 13/346/543/826/828.
PERRIN_F13 = ["13", "69", "124", "346", "543", "788", "826", "828", "983", "1689"]
PERRIN_F13_CORE = ["13", "346", "543", "826", "828"]
OFFICIAL_F13 = PERRIN_F13
# Early "Alexandrian" group — loose in John (consensus, not a tight clade): primary witnesses.
# NOTE: no published John-specific membership list exists for this grouping; it is our
# construction from the standard early-witness set and is labelled 'manual' downstream.
ALEXANDRIAN_CORE = ["P66", "P75", "01", "03", "019", "04", "032"]

# Tight cores used ONLY by the clade-level tests (monophyly gate, bootstrap, sensitivity) — the
# benchmark a correct method must recover. They are subsets of the official lists above:
#   - f1 core = Welsby's primary core (1+1582 with their closest allies 118, 209). The full
#     OFFICIAL_F1 is internally heterogeneous in John (565/1192/1210 have Byzantine affinities),
#     so clade tests use the core; silhouette/ARI validate the full family as a cluster.
#   - f13 core = OFFICIAL_F13 minus 1689, a late f13 member with a mixed profile in John.
F1_CORE = ["1", "1582", "118", "209"]
F13_CORE = [m for m in OFFICIAL_F13 if m != "1689"]
# Benchmark map consumed by metrics/genealogy.family_monophyly (the enforced monophyly gate).
KNOWN_FAMILIES = {"f1": F1_CORE, "f13": F13_CORE}


def source_of(ga: str) -> tuple[str, str]:
    """(family, family_source) for the published lists: the provenance flag names the actual
    publication behind each assertion, so 'iohannes_list'-style blurring cannot hide which
    claims rest on Welsby's John-specific study and which on the apparatus listing alone."""
    if ga in WELSBY_F1_JOHN and ga != "205":
        return "f1", "welsby_2014"
    if ga in F1_APPARATUS_ONLY:
        return "f1", "igntp_iohannes_apparatus"
    if ga in PERRIN_F13:
        return "f13", "perrin_2018"
    if ga in ALEXANDRIAN_CORE:
        return "Alexandrian", "manual"
    return "", ""
