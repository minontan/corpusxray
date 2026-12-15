"""Ask a question over a whole corpus in one long-context request."""
from __future__ import annotations

SYSTEM = (
    "You are a precise analyst of a document corpus. Answer ONLY from the documents. "
    "When one document has been obsoleted or updated by another, say which RFC is CURRENT. "
    "End your answer with exactly one line of the form 'CURRENT: RFC <number>' "
    "(comma-separate numbers only if several documents are current)."
)


def render(documents):
    parts = []
    for doc_id, text in documents:
        parts.append("===== BEGIN %s =====\n%s\n===== END %s =====" % (doc_id, text, doc_id))
    return "\n\n".join(parts)


def build_messages(documents, question):
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": render(documents) + "\n\nQUESTION: " + question},
    ]


def ask(client, documents, question, max_tokens=None):
    """One request, whole corpus in context."""
    return client.chat(build_messages(documents, question), max_tokens=max_tokens)
