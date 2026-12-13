# Hiring market research agent: write-up

## Architecture
A LangGraph `StateGraph` with a typed state. Each step is one node:
intake, check request, (ask user), plan, (review plan), fetch, (broaden), analyse batches, write brief.

Two conditional edges make the decisions. After `check_request`, unclear requests go to `ask_user`.
After `fetch`, fewer than 30 relevant postings go to `broaden` (at most twice); otherwise the
postings are split into batches of 50 and analysed in parallel with `Send`.

The state holds the request, the model's interpretation, the plan, the postings and the retry
count. Batch results, assumptions and errors use an `add` reducer, so parallel nodes can append to
them safely. The design splits language work from arithmetic: the LLM reads text, while Python
computes counts, percentiles and confidence, so the numbers are repeatable and explainable.

## Human-in-the-loop
`ask_user` calls `interrupt()` with 1-3 questions. The run is saved by a `MemorySaver` checkpointer
under its `thread_id`, and `Command(resume=answers)` continues it. LangGraph re-runs the
interrupted node from its start, so that node does nothing but interrupt. The request is then
re-read with the answers. It asks only once: if the answer is still vague, the agent chooses a
meaning and records the assumption. A second, optional pause lets the user edit the search plan.

## Failure modes
- **Undercounted skills:** Adzuna cuts descriptions at 500 characters. In the Bangalore sample
  even SQL was found in only 5 of 57 postings, so skill rankings are weak evidence.
- **Run-to-run variation:** the LLM's skill extraction differs slightly between runs, which can
  reorder skills that only a few postings mention.
- **Salary errors:** the pay period is guessed from the figure's size; only 5 of 57 Bangalore
  adverts disclosed pay.
- **Outlook is a proxy:** postings measure demand, not the supply of candidates.
- **Missed postings:** the title filter is strict and drops unusual wordings.
- **Wrong reading of a vague request:** after one question the agent guesses.
- **API trouble:** timeouts and rate limits are retried, then reported in the brief, which may
  then rest on partial data.

## What's next
Fetch fuller descriptions from a source that permits it; add a second jobs API; measure skill
extraction against hand-labelled postings; keep paused runs in a database; add login for saved
preferences; compare demand over time.
