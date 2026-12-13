"""Reviewed P4 assurance-profile policy.

The catalog owns the assurance classification for each case.  A caller may
select a case, but it may not lower the profile that the reviewed catalog
requires.  ``standard`` is the capability-aware WSL2 developer-storage
profile; ``enhanced`` retains the independently enforced authority contract.
"""
from __future__ import annotations

import re

import dev_storage_policy as p


STANDARD = "standard"
ENHANCED = "enhanced"
PROFILES = frozenset({STANDARD, ENHANCED})
CLASSIFICATIONS = frozenset({
    "STANDARD_REQUIRED", "ENHANCED_REQUIRED", "SHARED_REQUIRED",
    "PROTECTED_REJECTION_REQUIRED", "HISTORICAL_COMPATIBILITY",
    "NOT_APPLICABLE",
})
CASE_RE = re.compile(r"^Q(?:[0-9]|1[0-2])-[0-9]{3}$")


def _entries(catalog):
    entries = catalog.get("assurance_profiles") if isinstance(catalog, dict) else None
    if not isinstance(entries, list) or not entries:
        raise p.PolicyError("P4_ASSURANCE_CATALOG_MISSING")
    return entries


def validate_catalog(catalog):
    """Validate the additive case-profile index against the case catalog."""
    cases = catalog.get("cases") if isinstance(catalog, dict) else None
    if not isinstance(cases, list):
        raise p.PolicyError("P4_ASSURANCE_CATALOG_INVALID")
    case_ids = [row.get("case_id") for row in cases if isinstance(row, dict)]
    if len(case_ids) != len(cases) or len(set(case_ids)) != len(case_ids):
        raise p.PolicyError("P4_ASSURANCE_CATALOG_INVALID")
    indexed = {}
    for entry in _entries(catalog):
        if (not isinstance(entry, dict)
                or entry.get("profile") not in PROFILES
                or entry.get("classification") not in CLASSIFICATIONS
                or not isinstance(entry.get("case_ids"), list)
                or not entry["case_ids"]):
            raise p.PolicyError("P4_ASSURANCE_CATALOG_INVALID")
        for case_id in entry["case_ids"]:
            if (not isinstance(case_id, str) or not CASE_RE.fullmatch(case_id)
                    or case_id in indexed):
                raise p.PolicyError("P4_ASSURANCE_CATALOG_INVALID")
            indexed[case_id] = {
                "profile": entry["profile"],
                "classification": entry["classification"],
            }
    if set(indexed) != set(case_ids):
        raise p.PolicyError("P4_ASSURANCE_CATALOG_INCOMPLETE")
    if any((item["classification"] == "ENHANCED_REQUIRED") !=
           (item["profile"] == ENHANCED) for item in indexed.values()):
        raise p.PolicyError("P4_ASSURANCE_CATALOG_PROFILE_MISMATCH")
    if any(item["classification"] != "ENHANCED_REQUIRED"
           and item["profile"] != STANDARD for item in indexed.values()):
        raise p.PolicyError("P4_ASSURANCE_CATALOG_PROFILE_MISMATCH")
    return indexed


def for_case(case, catalog=None):
    """Return the authoritative profile/classification for one reviewed case."""
    if not isinstance(case, dict):
        raise p.PolicyError("P4_ASSURANCE_CASE_INVALID")
    case_id = case.get("case_id")
    if catalog is None:
        catalog = p.load_json(p.CONTRACT / "p4-qualification-cases.json")
    indexed = validate_catalog(catalog)
    if not isinstance(case_id, str):
        # A fixture without a reviewed case identity cannot opt into the
        # lighter profile.  Keep legacy/ad-hoc callers on the strict path.
        return {"profile": ENHANCED, "classification": "ENHANCED_REQUIRED"}
    try:
        return indexed[case_id]
    except KeyError as exc:
        # Unit-level ad hoc cases are legacy Enhanced-shaped fixtures.  They
        # retain the strict path until a reviewed catalog entry is supplied.
        return {"profile": ENHANCED, "classification": "ENHANCED_REQUIRED"}


def profile_for(case, catalog=None):
    return for_case(case, catalog)["profile"]


def classification_for(case, catalog=None):
    return for_case(case, catalog)["classification"]


def requires_enhanced(cases):
    return any(for_case(case)["profile"] == ENHANCED for case in cases)


def profile_digest(profile, classification):
    if profile not in PROFILES or classification not in CLASSIFICATIONS:
        raise p.PolicyError("P4_ASSURANCE_PROFILE_INVALID")
    return p.digest({"profile": profile, "classification": classification})
