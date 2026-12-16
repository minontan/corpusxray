"""The corpus is delimited by an unguessable per-run nonce."""

from corpusxray.ask import build_messages

DOCS = (("RFC1", "one"), ("RFC2", "two"))


def test_documents_are_delimited_by_a_shared_nonce():
    content = build_messages(DOCS, "q?")[-1]["content"]
    begin = content.split("===== BEGIN ")[1].split(" =====")[0]
    nonce, doc_id = begin.split(" ")
    assert doc_id == "RFC1"
    assert len(nonce) == 16
    assert "===== END %s RFC1 =====" % nonce in content
    assert "===== END %s RFC2 =====" % nonce in content
    assert nonce not in "".join(text for _, text in DOCS)
