"""Removing duplicates and off-topic postings. Plain Python, so it is repeatable."""

import re

LEVEL_WORDS = {"junior", "jr", "senior", "sr", "lead", "principal", "staff", "head",
               "intern", "trainee", "associate", "entry", "level", "mid", "i", "ii", "iii"}
SENIOR_MARKERS = {"senior", "sr", "lead", "principal", "staff", "head", "director", "manager"}
JUNIOR_MARKERS = {"junior", "jr", "intern", "trainee", "graduate", "apprentice", "fresher"}


def words(text):
    """Lowercase words with a trailing plural 's' removed."""
    found = re.findall(r"[a-z0-9+#]+", (text or "").lower())
    return {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found}


def is_relevant(title, titles, seniority=None):
    """A title is relevant if it contains every core word of at least one search title."""
    title_words = words(title)
    level = (seniority or "").lower()
    if any(k in level for k in ("senior", "lead", "principal", "staff")) and title_words & JUNIOR_MARKERS:
        return False
    if any(k in level for k in ("junior", "entry", "intern", "graduate", "fresher")) and title_words & SENIOR_MARKERS:
        return False
    for candidate in titles:
        core = words(candidate) - LEVEL_WORDS
        if core and core <= title_words:
            return True
    return False


def dedupe(postings):
    """Drop repeats by ID, then by same title + company + location (reposted adverts)."""
    seen_ids, seen_keys, unique = set(), set(), []
    for p in postings:
        key = tuple(" ".join(sorted(words(p[f]))) for f in ("title", "company", "location"))
        # Without a company name two different adverts would look alike, so use IDs only.
        repost = bool(p["company"]) and key in seen_keys
        if (p["id"] and p["id"] in seen_ids) or repost:
            continue
        seen_ids.add(p["id"])
        seen_keys.add(key)
        unique.append(p)
    return unique
