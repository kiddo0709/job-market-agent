"""Every tunable number in one place, with the reason for its value."""

MIN_RELEVANT = 30        # fewer relevant postings than this triggers a broader search
MAX_RETRIES = 2          # required by the specification
TARGET_POSTINGS = 150    # how many raw postings the first search aims for
MAX_DAYS_OLD = 30        # first search only looks at the last month
BATCH_SIZE = 50          # postings per LLM call; keeps input and output well inside limits
PAGE_SIZE = 50           # Adzuna results per page
MAX_PAGES = 5            # cap per tool call, to respect API rate limits

# Confidence depends on how many postings are behind a finding. With 30 or more,
# medians and shares move little when one posting changes; below 10, one posting
# can move them by 10 points or more.
HIGH_N = 30
MEDIUM_N = 10

MIN_SALARIES = 5         # do not quote a salary range from fewer disclosed salaries

# Countries covered by Adzuna, with the currency its salaries are quoted in.
COUNTRIES = {
    "at": "EUR", "au": "AUD", "be": "EUR", "br": "BRL", "ca": "CAD", "ch": "CHF",
    "de": "EUR", "es": "EUR", "fr": "EUR", "gb": "GBP", "in": "INR", "it": "EUR",
    "mx": "MXN", "nl": "EUR", "nz": "NZD", "pl": "PLN", "sg": "SGD", "us": "USD",
    "za": "ZAR",
}
