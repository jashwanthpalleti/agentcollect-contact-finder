"""
Mock provider client.

For the challenge there are no real calls. This wraps the canned fixtures and
gives back the three sources for a company: registry, listing, enrichment. Any
of them can be missing, and a missing source is a normal "not found", not an
error. The client doesn't judge the data, it just hands it over. All the
trust decisions happen in the resolver and the scorer.
"""

import json


class MockProviderClient:
    def __init__(self, fixtures_path):
        with open(fixtures_path, "r", encoding="utf-8") as fh:
            self._data = json.load(fh)

    def lookup(self, company_name):
        """
        Return {registry, listing, enrichment} for a company. Each is either the
        source's dict or None. A company that isn't in the fixtures at all comes
        back as all-None, which is the intentional "cannot verify" case.
        """
        record = self._data.get(company_name, {})
        return {
            "registry": record.get("registry"),
            "listing": record.get("listing"),
            "enrichment": record.get("enrichment"),
        }
