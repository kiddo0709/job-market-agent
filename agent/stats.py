"""All numbers in the brief are computed here, not by the LLM."""

from collections import Counter
from datetime import datetime, timezone
from statistics import median, quantiles

import requests

from . import config

# Adzuna does not say whether a figure is hourly, monthly or yearly, so it is
# inferred from its size: (below this = hourly, below this = monthly).
PERIOD_LIMITS = {"INR": (2_000, 100_000), "USD": (500, 15_000), "GBP": (300, 10_000),
                 "ZAR": (1_000, 100_000), "MXN": (1_000, 100_000), "BRL": (500, 30_000),
                 "PLN": (500, 40_000)}
DEFAULT_LIMITS = (500, 15_000)

SKILL_ALIASES = {
    "postgres": "PostgreSQL", "postgresql": "PostgreSQL", "js": "JavaScript", "javascript": "JavaScript",
    "ts": "TypeScript", "typescript": "TypeScript", "k8s": "Kubernetes", "kubernetes": "Kubernetes",
    "node": "Node.js", "nodejs": "Node.js", "node.js": "Node.js", "react.js": "React", "reactjs": "React",
    "react": "React", "powerbi": "Power BI", "power bi": "Power BI", "ms excel": "Excel",
    "microsoft excel": "Excel", "excel": "Excel", "sql": "SQL", "aws": "AWS",
    "amazon web services": "AWS", "gcp": "Google Cloud", "google cloud platform": "Google Cloud",
    "ml": "Machine Learning", "machine learning": "Machine Learning", "golang": "Go", "python": "Python",
}


def level(n, mixed=False):
    """Confidence from evidence size; mixed evidence drops it one step."""
    rank = 2 if n >= config.HIGH_N else 1 if n >= config.MEDIUM_N else 0
    return ["Low", "Medium", "High"][max(0, rank - int(mixed))]


def exchange_rate(source, target, get=requests.get):
    """Today's European Central Bank rate, or None if it cannot be fetched."""
    try:
        response = get("https://api.frankfurter.dev/v1/latest",
                       params={"base": source, "symbols": target}, timeout=10)
        response.raise_for_status()
        return float(response.json()["rates"][target])
    except (requests.RequestException, ValueError, KeyError):
        return None


def annual_salary(posting, currency):
    """Midpoint of an employer-disclosed salary as a yearly figure, else None."""
    if posting["salary_predicted"]:        # Adzuna's estimate is not disclosed pay
        return None
    values = [v for v in (posting["salary_min"], posting["salary_max"]) if v and v > 0]
    if not values:
        return None
    value = sum(values) / len(values)
    hourly_below, monthly_below = PERIOD_LIMITS.get(currency, DEFAULT_LIMITS)
    if value < hourly_below:
        return value * 2080                # 40 hours x 52 weeks
    if value < monthly_below:
        return value * 12
    return value


def pay_stats(postings, currency, rate=1.0):
    salaries = [s for s in (annual_salary(p, currency) for p in postings) if s]
    # Remove obvious data errors: more than 5x above or below the median.
    if salaries:
        mid = median(salaries)
        kept = [s * rate for s in salaries if mid / 5 <= s <= mid * 5]
    else:
        kept = []
    result = {"disclosed": len(salaries), "used": len(kept), "total": len(postings),
              "disclosure_share": len(salaries) / len(postings) if postings else 0.0}
    if len(kept) >= config.MIN_SALARIES:
        low, mid, high = quantiles(kept, n=4, method="inclusive")
        result.update(low=round(low), median=round(mid), high=round(high))
    return result


LEGAL_SUFFIXES = {"inc", "incorporated", "corp", "corporation", "ltd", "limited", "llc", "llp",
                  "plc", "gmbh", "pvt", "private", "co", "company"}


def employer_counts(postings):
    """Count postings per employer, treating "Oracle" and "Oracle Corporation" as one."""
    counts, names = Counter(), {}
    for p in postings:
        name = p["company"].strip()
        parts = name.lower().replace(".", "").replace(",", " ").split()
        while len(parts) > 1 and parts[-1] in LEGAL_SUFFIXES:
            parts.pop()
        if parts:
            key = " ".join(parts)
            counts[key] += 1
            names[key] = min(name, names.get(key, name), key=len)
    return Counter({names[key]: n for key, n in counts.items()})


def demand_stats(postings, now=None):
    now = now or datetime.now(timezone.utc)
    ages = []
    for p in postings:
        try:
            created = datetime.fromisoformat(p["created"].replace("Z", "+00:00"))
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            ages.append(max(0, (now - created).days))
        except ValueError:
            continue
    employers = employer_counts(postings)
    return {
        "count": len(postings),
        "dated": len(ages),
        "median_age_days": median(ages) if ages else None,
        "last_7_days": sum(a <= 7 for a in ages),
        "older_than_14_share": sum(a > 14 for a in ages) / len(ages) if ages else 0.0,
        "distinct_employers": len(employers),
        "top_employers": employers.most_common(5),
    }


def canonical_skill(name):
    cleaned = " ".join(name.split()).rstrip(" .,;")      # keep the dot in ".NET"
    return SKILL_ALIASES.get(cleaned.lower(), cleaned[:1].upper() + cleaned[1:])


def skill_stats(batch_results, top=10):
    """Count each skill once per posting, merging spelling and capitalisation variants."""
    counts, labels, seen = Counter(), {}, set()
    for batch in batch_results:
        for item in batch.get("postings", []):
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            names = {}
            for skill in item["skills"]:
                label = canonical_skill(skill)
                if label:
                    names[label.lower()] = label
            for key, label in names.items():
                counts[key] += 1
                labels.setdefault(key, label)
    return {"analysed": len(seen), "top": [(labels[k], n) for k, n in counts.most_common(top)]}


def outlook(demand):
    """Postings show demand, not the supply of candidates, so this is a proxy.

    Many employers hiring and most adverts still open after two weeks suggests
    the roles are not filling. Many employers alone suggests competition.
    """
    count, employers = demand["count"], demand["distinct_employers"]
    stale = demand["older_than_14_share"]
    if count < config.MEDIUM_N:
        return "Competitive", (f"Only {count} postings, too few to judge supply; "
                               "treated as the neutral middle rating.")
    if employers >= 15 and stale >= 0.6:
        return "Hard to fill", (f"{employers} employers are hiring and {stale:.0%} of adverts "
                                "have been open for over two weeks.")
    if employers >= 15 or count >= 50:
        return "Competitive", f"{count} postings from {employers} employers are chasing similar candidates."
    return "Favourable", f"Limited demand: {count} postings from {employers} employers."
