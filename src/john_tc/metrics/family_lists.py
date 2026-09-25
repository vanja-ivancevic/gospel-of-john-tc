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

# Family 1: published IGNTP "iohannes" family collation; Welsby 2014 (ANTF 45) is the definitive
# study. Listed are only the f1 members actually collated in our ECM apparatus set. The published
# f1 is larger (Welsby / IGNTP iohannes also include GA 131, 205, 872), but those three carry no
# attestation in the apparatus we ingest, so naming them here would assert a member that cannot vote.
OFFICIAL_F1 = ["1", "22", "118", "138", "209", "357", "565", "884", "994", "1192",
               "1210", "1278", "1582", "2193", "2372", "2575", "2713", "2886"]
# Family 13: matches Perrin 2018 (NTTSD 58) continuous-text membership for John exactly.
OFFICIAL_F13 = ["13", "69", "124", "346", "543", "788", "826", "828", "983", "1689"]
# Early "Alexandrian" group — loose in John (consensus, not a tight clade): primary witnesses.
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
