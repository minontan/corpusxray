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
in a single request (no chunking, no RAG, no embeddings), and the answer is
expected to cite the RFC numbers it relied on.

## The machine gate

`--check N` derives the expected answer from the RFC index itself (following
`obsoleted_by` transitively) and verifies that the answer names the current
terminal RFC. The model's prose is never the verdict.

This gate caught a real failure on the first run: with a corpus that did not
contain the modern documents, Savant answered "RFC 2616 is current" - and the
index says the chain ends at RFC 9111. FAIL. Corpus selection now always includes
the chain of the checked RFC, and the rerun:

    corpus: 17 RFCs, ~457k tokens
    answer: RFC 9111 is current; chain 9111 <- 7234 <- 2616 <- 2068
    PASS: the answer names the current RFC     (12s)

## Run it

```bash
python -m corpusxray.cli chains 7234
python -m corpusxray.cli ask "What is the current normative specification of HTTP caching?" \
    --topic HTTP --docs 15 --check 7234
```

`SUBQ_API_KEY` is read from the environment or `~/.hermes/.env`; it is never
printed. Corpora are fetched at runtime and cached under `data/` (git-ignored).

## Tests

```bash
python -m pytest tests -q     # 14 passed
```
