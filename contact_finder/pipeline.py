"""
The pipeline.

CSV in, one resolved contact record per company out, with the path from raw
sources to the decision kept in an audit trail. For each company we ask all
three sources, cross-reference what they say, score it, and gate on the
threshold. Below the bar, or anything we can't attribute, comes back as an
honest blank flagged for human review, never a fabricated contact.
"""

import csv

from . import scoring
from .normalize import (
    extract_role_hint,
    names_match,
    email_matches_name,
)

# From CLARIFICATIONS: confidence below this routes to a human with an empty
# contact. Precision over recall, so a high review rate on hard rows is the
# point, not a bug.
CONFIDENCE_THRESHOLD = 70


def _resolve(company_name, sources):
    """
    Cross-reference the three sources into a single candidate. Returns
    (record_fields, evidence, provenance) without scoring yet.
    """
    registry = sources["registry"]
    listing = sources["listing"]
    enrichment = sources["enrichment"]

    # --- people the sources name -------------------------------------------
    reg_name = registry.get("name") if registry else None
    reg_role = registry.get("role") if registry else None

    listing_name_raw = listing.get("name") if listing else None
    listing_name, listing_role_hint = extract_role_hint(listing_name_raw)
    listing_name = listing_name or None

    # Pick the contact. Registry first when it names a real person; a registry
    # decision-maker outranks a role-less listing name. Fall back to the listing.
    contact_name = None
    contact_role = None
    name_source = None

    reg_is_dm = bool(reg_name) and scoring.role_rank(reg_role) > 0
    reg_is_agent = bool(reg_name) and scoring.is_non_decision_maker(reg_role)

    if reg_is_dm:
        contact_name, contact_role, name_source = reg_name, reg_role, registry
    elif listing_name:
        contact_name = listing_name
        contact_role = listing_role_hint or "Unknown"
        name_source = listing
    elif reg_name:  # only an agent, but it's a real name of record
        contact_name, contact_role, name_source = reg_name, reg_role, registry

    # --- agreement / conflict between the two named sources ----------------
    name_agreement = False
    name_conflict = False
    if reg_name and listing_name:
        if names_match(reg_name, listing_name):
            name_agreement = True
        else:
            name_conflict = True

    # --- contact channel ---------------------------------------------------
    enr_email = enrichment.get("email") if enrichment else None
    enr_phone = enrichment.get("phone") if enrichment else None
    listing_phone = listing.get("phone") if listing else None
    reg_conf = enrichment.get("provider_confidence") if enrichment else None

    # Prefer a direct email when we have an identified person; otherwise a phone.
    # Either works for outreach, but an email to a named person is the cleaner
    # path to a decision-maker.
    channel = None
    channel_source = None
    if enr_email and contact_name:
        channel = enr_email
        channel_source = enrichment
    elif enr_phone:
        channel = enr_phone
        channel_source = enrichment
    elif listing_phone:
        channel = listing_phone
        channel_source = listing
    elif enr_email:  # email but no identified person (generic inbox)
        channel = enr_email
        channel_source = enrichment

    channel_corroborated = bool(
        listing_phone and enr_phone and listing_phone == enr_phone
    )
    email_consistent = bool(
        enr_email and contact_name and email_matches_name(enr_email, contact_name)
    )

    # --- provenance: every source that contributed something we used ------
    provenance = []
    for src in (registry, listing, enrichment):
        if src and src.get("source_url"):
            provenance.append(src["source_url"])

    evidence = {
        "has_registry_decision_maker": reg_is_dm,
        "has_registry_agent_only": reg_is_agent and not reg_is_dm,
        "has_listing_name": bool(listing_name),
        "name_agreement": name_agreement,
        "name_conflict": name_conflict,
        "has_channel": bool(channel),
        "channel_corroborated": channel_corroborated,
        "email_consistent": email_consistent,
        "enrichment_confidence": reg_conf,
    }

    fields = {
        "contact_name": contact_name or "",
        "contact_role": contact_role or "",
        "channel": channel or "",
    }
    return fields, evidence, provenance


def process_company(company_name, client):
    sources = client.lookup(company_name)
    fields, evidence, provenance = _resolve(company_name, sources)
    score, breakdown = scoring.compute(evidence)

    # Gate. Review if under the bar, or if we never found a person or a channel.
    needs_review = (
        score < CONFIDENCE_THRESHOLD
        or not fields["contact_name"]
        or not fields["channel"]
    )

    # On review we blank the channel (we won't hand over a contact we aren't sure
    # of) but keep the candidate name/role so the human has a lead to verify, not
    # a blank row. The needs_human_review flag and the score say "don't trust this
    # yet". The score and provenance still travel so the call is reproducible.
    emitted_channel = "" if needs_review else fields["channel"]

    record = {
        "company_name": company_name,
        "contact_name": fields["contact_name"],
        "contact_role": fields["contact_role"],
        "contact_email_or_phone": emitted_channel,
        "confidence_score": score,
        "source": "; ".join(provenance),
        "needs_human_review": needs_review,
    }
    audit = {
        "company_name": company_name,
        "confidence_score": score,
        "score_breakdown": breakdown,
        "evidence": evidence,
        "provenance": provenance,
        "candidate_channel_withheld": fields["channel"] if needs_review else None,
    }
    return record, audit


def run(csv_path, client):
    records, audits = [], []
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            company = row["company_name"].strip()
            record, audit = process_company(company, client)
            records.append(record)
            audits.append(audit)
    return records, audits
