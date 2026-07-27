# Knowledge Base Workflow

Objective: give `kb_retrieval.py` a small set of policy docs it can search deterministically — no embeddings API, no vector DB, so this step stays free and predictable.

## Structure

Each doc in `data/kb/*.md` is a `# Title` followed by `- ` bullet points. Every bullet is treated as one independently retrievable chunk (see `tools/kb_retrieval.py`) — so write bullets as **self-contained policy statements**, not fragments that only make sense with the bullet above or below them.

Good bullet: `- Duplicate charges: verified duplicate charges are refunded in full within 5 business days. The actual refund transaction requires human approval before it's issued.`

Bad bullet (not self-contained): `- Also requires approval.`

## How retrieval works

`kb_retrieval.retrieve(query_text, top_k=3)` tokenizes the query (classification category + key facts + requested action + raw message text) and the KB, strips a small stopword list, and scores each bullet by word overlap. No semantic matching — a bullet only surfaces if it shares actual words with the query. This is a known limitation (see `README.md`'s production swap-in map for the real fix: a vector-search KB), but it keeps the demo dependency-free and the retrieval step fully auditable — you can always see *why* a snippet was picked.

## Updating the KB

1. Edit or add a `.md` file under `data/kb/`.
2. Re-run `python tools/run_batch.py` (or `python tools/kb_retrieval.py "<test query>"`) to sanity-check retrieval before relying on it in a draft.
3. If a category of request keeps landing with no relevant snippet (empty `kb_sources_used` in the draft), that's a signal to add a bullet, not to let the model improvise policy.

## Related

[[README]] · [[intake_and_triage]]
