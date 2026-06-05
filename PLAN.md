# PLAN.md

## Architecture

The job is simple to state: a CSV of company_name and mailing_address goes in, and one resolved contact record per company comes out, with the path from raw sources to that decision visible. So I'd build it as a short pipeline, not a monolith:

1. Normalize first. Clean the company name and address into stable keys before anything else, because every match downstream depends on it. Junk in, junk matched.
2. Per-company orchestrator. For each row, fan out to the available sources and collect whatever each returns: a name, a role, an email, a phone, and the source it came from. A source returning nothing is a normal answer, not an error.
3. Resolver. Cross-reference the candidates and fuzzy-match the person across sources, because the same human shows up as "Bob" in one place and "Robert" in another, or as "S. Murphy" and "Sean Murphy." Collapse those to one person.
4. Scorer. Turn the agreement, or the disagreement, into an explainable confidence number.
5. Gate and output. Anything below the bar, or anything I can't attribute to a source, comes out as an empty contact with needs_human_review set and the reason logged. Everything else comes out with its sources attached.

The thing I care about most in the shape: each company collapses to a single record, and I can replay exactly why that record looks the way it does.

## Sources & strategy

I don't know the exact sources yet, but I know I need more than one, because no single source is trustworthy on its own. The kinds I'd combine:

- A business-registry source. Gives an officially filed name and role, which is the strongest signal when it's there, but it's often a registered agent rather than the actual decision-maker, and it's frequently missing for tiny businesses.
- A listing or maps source. Gives a business phone and sometimes a name, but the phone is usually a front desk and the name is often role-less or informal, like "Jeff (manager)."
- An enrichment source. Gives a candidate email or phone with its own self-reported confidence, and it's the weakest of the three: it will hand back plausible-looking guesses that are simply wrong.

My strategy is to treat each source as an independent vote and let agreement do the heavy lifting. Two independent sources naming the same person is worth far more than one source sounding confident. A single unverifiable source caps the score low on purpose.

## Quality

Dedupe: key on normalized company plus normalized contact name, so the same person under different surface forms collapses into one record. Keep the most complete version and carry every source it came from.

Confidence score: additive and explainable, no black box. Start low. Add for each independent source that agrees on the same person. Add for role specificity, since a named owner beats a titled manager beats a role-less name. Let an enrichment provider's own confidence nudge the score but never dominate it. Cap or subtract when sources conflict on who the person is, or when there's only one weak source. I want to be able to point at any score and say which signals produced it.

Provenance: every value I emit carries the source it came from. I never output a contact I can't attribute to at least one source. If I can't trace it, it doesn't ship.

Cannot-verify: if nothing comes back, or only a weak single source does, or the sources disagree on the person, I return an empty contact with needs_human_review true and the reason recorded. An honest blank is a correct answer here, not a failure.

False-positive risk: the real danger isn't a missing contact, it's a precise-looking wrong one, like an email that's actually a guess or a registered agent who has nothing to do with paying the bill. I've shipped a silent-correction fallback before and watched it misattribute records that nobody caught for months, so I don't do silent fixes anymore. Low confidence is made visible and sent to a human. It is never quietly auto-filled.

## Privacy / compliance

What I will do: use business contact information only, record provenance on every value so anything can be audited or pulled back, and support suppression so an opt-out drops out and stays out. I'd build the audit trail in from the start, because retrofitting it later is painful and you usually need it exactly when you didn't log it.

What I won't do: scrape personal or home contact data, pull anything from behind a login, use dark-pattern scraping, or infer a person's identity from protected characteristics. I'd assume US B2B scope unless told otherwise.

## Clarifying questions

1. How bad is a wrong contact compared to a missing one?
   - Why it matters: this single answer sets the confidence threshold and how aggressively I auto-act versus abstain. Most of the design is downstream of it.
   - Default if unanswered: I optimize for precision. In a collections context a wrong contact can mean chasing the wrong person, with reputational and legal cost, so I'd set a conservative bar and route the uncertain to a human.
   - What changes: more tolerance for misses pushes the threshold up and grows the review queue. Tolerance for wrong contacts, say if a human verifies before any outreach anyway, lets me lower the bar and surface more candidates.

2. Who exactly counts as the right decision-maker, and is there a priority order?
   - Why it matters: an owner, a CFO, an AP manager, and an office manager are reachable through different sources and carry different confidence, so the target persona changes which source I trust and which role I'll accept.
   - Default if unanswered: I treat a named owner or a finance/AP contact as primary, tag every contact with its role, and prefer a role-confirmed person over a role-less name even when the role-less one comes with a phone. For a very small business I default to the owner.
   - What changes: a strict persona like AP-only means I down-rank owner-only matches and lean on sources that surface finance roles. A loose "any reachable human at the business" target lets me accept listing-level contacts at higher confidence.

3. What sourcing and compliance limits am I building inside of?
   - Why it matters: it decides which sources are allowed, what I can store, and how much audit and suppression machinery I need from day one instead of bolted on later.
   - Default if unanswered: US B2B, business info only, provenance on every value, suppression supported, nothing from behind a login or from personal contexts.
   - What changes: tighter rules, like named allowed providers, regional limits, or GDPR for any non-US data, narrow my source set and raise the provenance bar. Looser rules let me add more enrichment sources, though I'd keep the audit trail regardless.
