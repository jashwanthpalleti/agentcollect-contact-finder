# Contact Finder

A small, honest slice that takes a CSV of `company_name, mailing_address` and
returns one decision-maker contact per company, scored, sourced, and flagged for
human review when it can't be verified. It runs against the mocked providers in
`mocks/`, not real APIs.

## Run it

```bash
python run.py
# or point it at other files:
python run.py --companies data/companies.csv --fixtures mocks/enrichment_responses.json
```

It writes `results.csv` (the per-row output) and `audit.json` (the score
breakdown for every company), and prints a summary.

No dependencies beyond the Python standard library.

## What it does, and why it's built this way

This follows the plan I committed before reading the clarifications. The shape:

1. **Normalize** company and person names first, because every match downstream
   depends on clean keys.
2. **Per-company orchestrator** asks all three sources. A source returning
   nothing is a normal "not found", not an error.
3. **Resolver** cross-references the sources and fuzzy-matches the person across
   them, so "Bob Kowalski" and "Robert Kowalski", or "S. Murphy" and "Sean
   Murphy", collapse to one human.
4. **Scorer** turns agreement (or conflict) into an explainable confidence
   number.
5. **Gate** routes anything below the threshold, or anything with no person or
   no channel, to human review with an empty contact.

Each company collapses to a single record, and `audit.json` lets you replay
exactly why that record looks the way it does.

## The confidence score

Additive and fully explainable, no model. Every point logged with a reason:

| Signal | Points |
|---|---|
| Named decision-maker from the registry | +35 |
| Registered agent only (named, but not who pays) | +10 |
| Listing gave a usable person name | +15 |
| Two sources independently name the same person | +30 |
| Two sources name *different* people (conflict) | -40 |
| We have an email or phone to actually use | +15 |
| Same channel confirmed by a second source | +15 |
| Email local part matches the named person | +10 |
| Enrichment provider's own confidence | + up to 15 (nudge, capped) |

Agreement across independent sources does the heavy lifting. A single weak
source can't climb on its own, and a conflict pulls the score down hard. The
enrichment provider's self-reported confidence is allowed to nudge but never to
dominate, because it's the source most likely to hand back a confident guess.

## How it adapts to the clarifications

- **Threshold 70.** Below it, `contact_email_or_phone` comes back empty and
  `needs_human_review` is true.
- **Precision over recall.** On this dataset that's 7 verified and 23 routed to
  review, which is the intended result, not a miss. A confident, traceable
  contact beats three guesses.
- **Decision-maker priority.** A registered agent is treated as a name of record,
  not a target, so it scores low. Owner / AP / finance roles outrank a role-less
  listing name.
- **Provenance.** Every emitted value carries the `mock://` source URLs it came
  from. Nothing ships that can't be attributed to at least one source.

## On "cannot verify"

When a row goes to review, the channel is withheld (I won't hand over a contact
I'm not sure of), but the candidate name and role stay in the row and the
withheld channel is recorded in `audit.json`. So the human gets a lead to
verify, with the score and sources attached, instead of either a blank row or a
contact dressed up as certain.

## Layout

```
contact_finder/
  normalize.py    name keys + fuzzy person matching (nicknames, initials)
  providers.py    mock provider client
  scoring.py      the additive, explainable confidence model
  pipeline.py     orchestrate -> resolve -> score -> gate
run.py            CLI: writes results.csv + audit.json
```

## What I'd do next (out of scope for the slice)

- Back the nickname list with a real dataset instead of the hand-kept starter set.
- Add address-based disambiguation when two businesses share a name.
- Make the scoring weights configurable per client, since the cost of a wrong
  contact isn't the same for every customer.
