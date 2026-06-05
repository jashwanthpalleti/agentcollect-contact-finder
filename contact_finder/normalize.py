"""
Normalization and name matching.

Everything downstream depends on clean keys, so this runs first. The two jobs
here: turn a company name into a stable key, and decide whether two person
names from different sources are the same human. The second one is the hard
part, because the same person shows up as "Bob" in one source and "Robert" in
another, or as "S. Murphy" and "Sean Murphy".
"""

import re
from difflib import SequenceMatcher

# Common company suffixes. Stripped only for the dedupe/match key, never from
# what we display back.
_COMPANY_SUFFIXES = {
    "llc", "inc", "co", "corp", "company", "group", "ltd", "incorporated",
    "services", "service",
}

# Titles we drop before comparing people.
_TITLES = {"dr", "mr", "mrs", "ms", "miss", "prof"}

# Starter nickname map. This is deliberately small. In production I'd back this
# with a real nickname dataset rather than hand-maintaining it, but the common
# ones cover most of what shows up in US small-business registries.
# TODO: replace with a sourced nickname dataset before this is more than a slice.
_NICKNAMES = {
    "bob": "robert", "rob": "robert", "bobby": "robert",
    "bill": "william", "will": "william", "billy": "william",
    "jim": "james", "jimmy": "james",
    "mike": "michael", "mickey": "michael",
    "tom": "thomas", "tommy": "thomas",
    "dan": "daniel", "danny": "daniel",
    "dave": "david",
    "joe": "joseph",
    "jeff": "jeffrey",
    "tony": "anthony",
    "chris": "christopher",
    "steve": "stephen", "steven": "stephen",
    "ed": "edward", "eddie": "edward",
    "ken": "kenneth",
    "sam": "samuel",
    "rick": "richard", "rich": "richard", "dick": "richard",
    "andy": "andrew",
    "matt": "matthew",
    "nick": "nicholas",
    "greg": "gregory",
}


def normalize_company(name):
    """Lowercase, drop punctuation and a trailing suffix, collapse spaces."""
    cleaned = re.sub(r"[^a-z0-9 ]", " ", name.lower())
    tokens = [t for t in cleaned.split() if t]
    while tokens and tokens[-1] in _COMPANY_SUFFIXES:
        tokens.pop()
    return " ".join(tokens)


def extract_role_hint(raw_name):
    """Pull a role out of a name like 'Jeff (manager)'. Returns (name, role|None)."""
    if not raw_name:
        return raw_name, None
    m = re.search(r"\(([^)]+)\)", raw_name)
    role = m.group(1).strip() if m else None
    name = re.sub(r"\([^)]*\)", "", raw_name).strip()
    return name, role


def normalize_person(name):
    """Lowercase, drop titles and punctuation. Returns a list of name tokens."""
    if not name:
        return []
    name, _ = extract_role_hint(name)
    cleaned = re.sub(r"[^a-z ]", " ", name.lower())
    return [t for t in cleaned.split() if t and t not in _TITLES]


def _canonical_first(token):
    """Map a nickname to its canonical form so Bob and Robert line up."""
    return _NICKNAMES.get(token, token)


def names_match(a, b):
    """
    Are these two names the same person? Handles exact, nickname, single-initial,
    and close-spelling cases. Conservative on purpose: a false match here is the
    kind of thing that misattributes a contact, so I'd rather say "not sure" and
    let the score reflect it than force a merge.
    """
    ta, tb = normalize_person(a), normalize_person(b)
    if not ta or not tb:
        return False

    # Surnames have to agree (last token). If those differ, it's a different person.
    if ta[-1] != tb[-1]:
        return False

    first_a, first_b = ta[0], tb[0]

    # Same first name.
    if first_a == first_b:
        return True

    # Nickname either direction (Bob -> Robert).
    if _canonical_first(first_a) == _canonical_first(first_b):
        return True

    # One side is just an initial (S. Murphy vs Sean Murphy).
    if len(first_a) == 1 or len(first_b) == 1:
        if first_a[0] == first_b[0]:
            return True

    # Last resort: very close spelling on the first name.
    if SequenceMatcher(None, first_a, first_b).ratio() >= 0.9:
        return True

    return False


def email_matches_name(email, name):
    """
    Soft corroboration: does an email's local part look like it belongs to this
    person? e.g. d.ortega@... for Daniel Ortega. Not proof, just a nudge.
    """
    if not email or not name:
        return False
    local = email.split("@", 1)[0].lower()
    local_tokens = set(re.split(r"[._\-]+", local))
    name_tokens = set(normalize_person(name))
    if not name_tokens:
        return False
    # Surname present in the local part is the strongest signal.
    surname = normalize_person(name)[-1]
    if surname in local_tokens:
        return True
    # Or first-initial + surname packed together (dortega).
    first = normalize_person(name)[0]
    if local.startswith(first[0]) and surname in local:
        return True
    return False
