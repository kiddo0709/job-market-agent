"""The Adzuna jobs API, exposed to the model as a LangChain tool."""

import os
import time

import requests
from langchain_core.tools import tool

from . import config

BASE_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"


class AdzunaClient:
    """Fetches one page at a time, retrying rate limits, timeouts and server errors."""

    def __init__(self, app_id=None, app_key=None, session=None, sleep=time.sleep):
        self.app_id = app_id or os.getenv("ADZUNA_APP_ID", "")
        self.app_key = app_key or os.getenv("ADZUNA_APP_KEY", "")
        self.session = session or requests.Session()
        self.sleep = sleep

    def search_page(self, country, page, params):
        """Return (raw_results, error_message). Never raises."""
        url = BASE_URL.format(country=country, page=page)
        query = {"app_id": self.app_id, "app_key": self.app_key,
                 "results_per_page": config.PAGE_SIZE, **params}
        error = ""
        for attempt in range(3):
            try:
                response = self.session.get(url, params=query, timeout=20)
                if response.status_code == 200:
                    return response.json().get("results", []), None
                # Only the status code is reported: the URL contains the API key.
                error = f"Adzuna returned HTTP {response.status_code}"
                if response.status_code not in (429, 500, 502, 503, 504):
                    break
            except requests.Timeout:
                error = "Adzuna request timed out"
            except (requests.RequestException, ValueError) as exc:
                error = f"Adzuna request failed ({type(exc).__name__})"
            if attempt < 2:
                self.sleep(2 ** (attempt + 1))
        return [], error


def to_posting(raw):
    """Keep only the fields the agent uses."""
    return {
        "id": str(raw.get("id", "")),
        "title": raw.get("title") or "",
        "company": (raw.get("company") or {}).get("display_name") or "",
        "location": (raw.get("location") or {}).get("display_name") or "",
        "description": raw.get("description") or "",
        "created": raw.get("created") or "",
        "salary_min": raw.get("salary_min"),
        "salary_max": raw.get("salary_max"),
        "salary_predicted": str(raw.get("salary_is_predicted", "0")) == "1",
        "url": raw.get("redirect_url") or "",
    }


def make_search_tool(client):
    """Build the @tool around a client, so tests can pass a fake one."""

    @tool(response_format="content_and_artifact")
    def search_jobs(what: str, country: str, where: str = "", max_days_old: int = 30,
                    pages: int = 1, distance_km: int = 0, must_include: str = ""):
        """Search real job postings.

        Args:
            what: job title to search for
            country: two-letter country code, e.g. in, us, gb
            where: city or state; empty searches the whole country
            max_days_old: only postings created within this many days
            pages: number of result pages to fetch, 50 postings each
            distance_km: search radius around `where`; 0 uses the API default
            must_include: a word every posting must contain, e.g. remote
        """
        params = {"what": what, "max_days_old": max_days_old}
        if where:
            params["where"] = where
            if distance_km:
                params["distance"] = distance_km
        if must_include:
            params["what_and"] = must_include

        postings, errors = [], []
        for page in range(1, max(1, min(pages, config.MAX_PAGES)) + 1):
            results, error = client.search_page(country.lower(), page, params)
            if error:
                errors.append(error)
                break
            postings += [to_posting(r) for r in results]
            if len(results) < config.PAGE_SIZE:
                break
        summary = f"{len(postings)} postings for '{what}'"
        return summary, {"postings": postings, "errors": errors}

    return search_jobs
