#!/usr/bin/env python3
"""
Entry point.

  python run.py
  python run.py --companies data/companies.csv --fixtures mocks/enrichment_responses.json

Writes results.csv (the per-row output the challenge asks for) and audit.json
(the score breakdown for every company, so any decision can be replayed), and
prints a short summary so you can see the precision/recall split at a glance.
"""

import argparse
import csv
import json

from contact_finder.pipeline import run, CONFIDENCE_THRESHOLD
from contact_finder.providers import MockProviderClient

FIELDNAMES = [
    "company_name",
    "contact_name",
    "contact_role",
    "contact_email_or_phone",
    "confidence_score",
    "source",
    "needs_human_review",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--companies", default="data/companies.csv")
    ap.add_argument("--fixtures", default="mocks/enrichment_responses.json")
    ap.add_argument("--results", default="results.csv")
    ap.add_argument("--audit", default="audit.json")
    args = ap.parse_args()

    client = MockProviderClient(args.fixtures)
    records, audits = run(args.companies, client)

    with open(args.results, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDNAMES)
        writer.writeheader()
        for r in records:
            writer.writerow(r)

    with open(args.audit, "w", encoding="utf-8") as fh:
        json.dump(audits, fh, indent=2)

    total = len(records)
    verified = sum(1 for r in records if not r["needs_human_review"])
    review = total - verified
    print(f"Processed {total} companies against the mock providers.")
    print(f"  verified (confidence >= {CONFIDENCE_THRESHOLD}): {verified}")
    print(f"  needs human review:                {review}")
    print(f"Wrote {args.results} and {args.audit}.")
    print()
    print("Verified contacts:")
    for r in records:
        if not r["needs_human_review"]:
            print(f"  {r['confidence_score']:>3}  {r['company_name']}"
                  f"  ->  {r['contact_name']} ({r['contact_role']})"
                  f"  {r['contact_email_or_phone']}")


if __name__ == "__main__":
    main()
