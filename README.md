# Hiring market research agent

Give it a role and a location. It collects real job postings from the Adzuna API and writes a
market brief (JSON and Markdown): demand, salary range, most-requested skills, recommendations
and a hiring outlook. If the request is ambiguous, it pauses and asks first.

Built with LangGraph and LangChain.

**Live app:** https://job-market-agent-9jmxbazqjvufmmcgtmwm3g.streamlit.app/

## Setup

Needs Python 3.11 or newer. On Windows, clone into a short path such as `C:\Projects`, because
some installed packages exceed the Windows path length limit in deep folders.

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
```

Fill in `.env` with a free [Adzuna](https://developer.adzuna.com) ID and key and a
[Gemini](https://aistudio.google.com) API key.

## Run

If requests take a minute or more, your network's IPv6 may be broken: set `FORCE_IPV4=1` in `.env`.

```bash
# web app
streamlit run app.py

# terminal
python cli.py --role "Data Analyst" --location "Bangalore"
python cli.py --role "Engineer" --location "Texas" --out samples/ambiguous

# tests (no keys or network needed)
pytest
```

Options: `--seniority`, `--work-mode`, `--currency`, `--user`, `--approve-plan`, `--out`.

## How it works

```mermaid
graph TD
  intake --> check_request
  check_request -- unclear --> ask_user
  ask_user --> check_request
  check_request -- clear --> plan
  plan --> review_plan --> fetch
  fetch -- too few, at most twice --> broaden --> fetch
  fetch -- "Send, one per batch" --> analyse_batch --> write_brief
  fetch -- nothing found --> write_brief
```

| File | Contents |
|---|---|
| `agent/graph.py` | The `StateGraph`, checkpointer and store |
| `agent/state.py` | Typed state, commented field by field |
| `agent/nodes.py` | One method per step, plus the two routing functions |
| `agent/tools.py` | Adzuna client and the `search_jobs` `@tool` |
| `agent/schemas.py` | Pydantic models for LLM output and the brief |
| `agent/stats.py` | Salary, demand, skill and outlook calculations |
| `agent/filtering.py` | Relevance filter and de-duplication |
| `agent/llm.py` | Models, retries, fallback model, rate limit |
| `agent/net.py` | Optional IPv4-only switch |

The LLM interprets the request, suggests job titles, makes the tool calls, extracts skills and
writes the summary. Python computes every number.

## Rules the agent follows

| Question | Rule |
|---|---|
| Enough postings? | At least 30 relevant ones |
| Relevant? | The job title contains every core word of a searched title |
| Duplicate? | Same ID, or same title, company and location |
| Broadening | Retry 1: related titles, 60 days, 50 km. Retry 2: 90 days, whole country |
| Confidence | High: 30+ postings. Medium: 10-29. Low: under 10. Mixed evidence drops one level |
| Mixed evidence | Pay: under 30% disclose, or the middle 50% is wider than half the median. Employers: the top one has under 3 |
| Outlook | Hard to fill: 15+ employers and 60%+ of adverts older than 14 days. Competitive: 15+ employers or 50+ postings. Favourable: otherwise. Under 10 postings: Competitive, marked as too thin to judge |

## Known limitations

- Adzuna returns only the first 500 characters of each description, so skills are badly
  undercounted.
- The hourly, monthly or yearly period of a salary is inferred from its size and can be wrong.
- Salaries Adzuna has estimated are ignored, so few postings may remain for the salary range.
- The outlook uses demand signals only. It does not know how many candidates exist.
- Adzuna covers a limited set of countries.
- Seniority only filters out clearly opposite titles. "On-site" and "hybrid" are not filtered.
- Remote search requires the word "remote" in the advert.
- A title worded very differently from the searched titles is dropped.
- Paused runs are held in memory and are lost if the process restarts.
- Saved preferences are keyed by a typed name, with no login.

## Data source

Job data: [The Adzuna API](http://www.adzuna.co.uk/). Adzuna's free tier is intended for
evaluation; check its terms before any other use.
