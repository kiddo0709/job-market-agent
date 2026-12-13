"""Turn the brief (a dict) into readable Markdown."""


def money(value, currency):
    return f"{currency} {value:,.0f}"


def to_markdown(brief):
    rec, outlook, notes = brief["recommendations"], brief["hiring_outlook"], brief["run_notes"]
    lines = [f"# Market brief: {brief['role']}, {brief['location']}", "",
             "## Summary", brief["summary"], "",
             "## Insights", "| Area | Finding | Confidence | Postings |", "|---|---|---|---|"]
    for i in brief["insights"]:
        finding = i["finding"].replace("|", "/")
        lines.append(f"| {i['dimension']} | {finding} | {i['confidence']} | {i['postings']} |")

    band = rec["salary_band"]
    if band:
        pay = (f"{money(band['low'], band['currency'])} to {money(band['high'], band['currency'])} a year "
               f"(median {money(band['median'], band['currency'])}, from {band['based_on']} salaries)")
    else:
        pay = "Not enough disclosed salaries to suggest a band"
    lines += ["", "## Recommendations",
              f"- **Job title:** {rec['job_title']}",
              f"- **Salary band:** {pay}",
              f"- **Lead with these skills:** {', '.join(rec['top_skills']) or 'not enough data'}",
              "", "## Hiring outlook", f"**{outlook['rating']}:** {outlook['reason']}",
              "", "## Run notes",
              f"- Postings fetched: {notes['postings_fetched']}; analysed: {notes['postings_analysed']}",
              f"- Times the search was broadened: {notes['search_retries']}"]
    for qa in notes["questions_and_answers"]:
        lines.append(f"- Asked: {qa['question']} Answer: {qa['answer'] or '(no answer)'}")
    lines += [f"- Assumption: {a}" for a in notes["assumptions"]]
    lines += [f"- Problem: {e}" for e in notes["errors"]]
    lines += ["", f"Data source: {brief['data_source']}"]
    return "\n".join(lines) + "\n"
