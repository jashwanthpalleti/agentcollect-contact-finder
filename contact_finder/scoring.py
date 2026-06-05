"""
Confidence scoring.

This is the part I most want to be able to defend, so it's additive and fully
explainable: no model, no opaque weighting. Every point that lands gets logged
with a reason, so for any company I can point at the score and say exactly which
signals produced it.

The shape of the logic, in plain terms:
  - agreement across independent sources is the real signal, so it's worth the most
  - a named decision-maker beats a registered agent beats a role-less name
  - an enrichment provider's own confidence is allowed to nudge, never to dominate
  - conflict between sources (two different names) pulls the score down hard
  - a single weak source can't climb on its own
"""

# Roles that count as a real decision-maker. Ranked loosely by who you'd most
# want to reach to drive a payment.
DECISION_MAKER_ROLES = {
    "accounts payable": 5, "ap": 5, "ap manager": 5,
    "owner": 4, "founder": 4, "president": 4, "principal": 4, "partner": 4,
    "ceo": 4,
    "cfo": 4, "finance": 4, "finance lead": 4,
    "manager": 2, "office manager": 2, "general manager": 2,
}

# Roles that are a person of record but usually not who pays the bill.
NON_DECISION_MAKER_ROLES = {"registered agent", "agent"}

POINTS = {
    "registry_decision_maker": 35,   # named person with a real DM role from the registry
    "registry_agent_only": 10,       # named, but only a registered agent
    "listing_named": 15,             # listing gave us a usable person name
    "name_agreement": 30,            # two sources independently name the same person
    "name_conflict": -40,            # two sources name clearly different people
    "contact_channel": 15,           # we actually have an email or phone to use
    "channel_corroborated": 15,      # same channel confirmed by a second source
    "email_consistent": 10,          # email local part matches the named person
}

ENRICHMENT_NUDGE_CAP = 15            # most an enrichment provider's own score can add


def role_rank(role):
    if not role:
        return 0
    return DECISION_MAKER_ROLES.get(role.strip().lower(), 0)


def is_non_decision_maker(role):
    return bool(role) and role.strip().lower() in NON_DECISION_MAKER_ROLES


def compute(evidence):
    """
    Take the resolved evidence for one company and return (score, breakdown).
    breakdown is a list of (reason, points) so the audit trail can show the math.
    """
    score = 0
    breakdown = []

    def add(reason, pts):
        nonlocal score
        score += pts
        breakdown.append({"signal": reason, "points": pts})

    if evidence["has_registry_decision_maker"]:
        add("registry_decision_maker", POINTS["registry_decision_maker"])
    elif evidence["has_registry_agent_only"]:
        add("registry_agent_only", POINTS["registry_agent_only"])

    if evidence["has_listing_name"]:
        add("listing_named", POINTS["listing_named"])

    if evidence["name_agreement"]:
        add("name_agreement", POINTS["name_agreement"])
    if evidence["name_conflict"]:
        add("name_conflict", POINTS["name_conflict"])

    if evidence["has_channel"]:
        add("contact_channel", POINTS["contact_channel"])
    if evidence["channel_corroborated"]:
        add("channel_corroborated", POINTS["channel_corroborated"])
    if evidence["email_consistent"]:
        add("email_consistent", POINTS["email_consistent"])

    conf = evidence["enrichment_confidence"]
    if conf is not None:
        nudge = min(round(conf * 0.2), ENRICHMENT_NUDGE_CAP)
        if nudge:
            add(f"enrichment_self_confidence({conf})", nudge)

    # Clamp. A score is a 0-100 thing; the raw sum can overshoot when everything
    # agrees, and that's fine, it just means "very sure".
    score = max(0, min(100, score))
    return score, breakdown
