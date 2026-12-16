# CorpusXray

Ask questions that span an **entire document corpus** in one long-context
request, and check the answer against the corpus's own metadata instead of
trusting the prose.

The demo corpus is the RFC series: 9,880 issued documents (the index also has
`Not Issued` slots). Questions like *"what is the current normative state of HTTP
caching?"* cannot be answered from the newest-looking document alone - the real
answer lives in an obsoletes/updates chain that spans decades.

## How SubQ Savant is used

Savant does the long-context work: the whole selected slice of documents is sent
in a single request (no chunking, no RAG, no embeddings), and the answer must end
with a declared `CURRENT:` line.

## The machine gate

`--check N` derives the expected answer from the RFC index itself (following
`obsoleted_by` transitively) and compares it with the model's declared
`CURRENT:` line by **exact set equality**. Every `CURRENT:` line in the answer
is read and they must all agree: an answer that declares one set and then
contradicts itself on a later line fails. A number that merely appears in the
prose is not a claim, so an answer that lists every RFC number - or asserts the
wrong RFC is current while mentioning the right one - fails.

This gate caught a real failure on the first run: with a corpus that did not
contain the modern documents, Savant answered "RFC 2616 is current" - and the
index says the chain ends at RFC 9111. FAIL. Corpus selection now always includes
the chain of the checked RFC, and the rerun (saved in `reports/ask_http.md`):

    corpus: 17 RFCs, ~457,413 tokens
    chain from 7234: RFC7234 -> RFC9111
    answer: "RFC 9111 ... supersedes RFC 7234 ..."
    CURRENT: RFC 9111
    PASS: the CURRENT line matches the index

## Run it

```bash
python -m pip install -e ".[test]"     # optional: needed for pytest
python -m corpusxray.cli chains 7234
python -m corpusxray.cli ask "What is the current normative specification of HTTP caching?" \
    --topic HTTP --docs 15 --check 7234
python -m corpusxray.cli ask "..." --topic HTTP --docs 15 --order oldest   # historical slice
python -m corpusxray.cli ask "..." --topic HTTP --docs 15 --check 7234 --mock
```

`--topic` matches RFC titles; `--order newest` (the default) takes the most
recent matches and `--order oldest` the earliest. The chain of the `--check`
RFC is always added to the corpus, in numeric order. `--mock` runs the pipeline
with no key, handing the mock the index-derived answer: it exercises the
plumbing and can never prove anything about a model.

`SUBQ_API_KEY` is read from the environment (or a `.env` file at the repo root);
it is never
printed. Corpora are fetched at runtime and cached under `data/` (git-ignored).

## Where this is useful

The pattern generalises to any corpus whose documents supersede, amend or
version each other and whose metadata can be checked independently:

- **Standards and specifications** (this demo): "what is the current normative
  state of X?" across decades of RFCs.
- **Regulated policy and statute sets**: current rule after amendments, with the
  answer checked against the amendment metadata rather than the model's prose.
- **Clinical and procedural guidelines**: which recommendation is current across
  successive versions, where outdated and current text sit side by side.
- **Due diligence and data rooms**: one request over the whole room, with a
  declared claim line that can be audited afterwards.
- **Documentation drift**: an organisation's docs against what its software does
  now, where the "current" document is not the newest file.

The verification gate needs metadata ground truth (obsoleted_by, superseded_by,
version or effective-date fields). Without it CorpusXray still answers questions
over the corpus - it just cannot machine-check the answer.

## Limits

- Savant may already know famous RFCs from pretraining, so a PASS is not proof
  that the long context was what decided it. The gate checks the claim, not the
  provenance of the knowledge.

## Tests

```bash
python -m pytest tests -q     # 37 passed, 1 skipped (the real-index smoke test skips until data/ is fetched)
```
