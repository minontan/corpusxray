"""corpusxray command line.

    python -m corpusxray.cli chains 7234
    python -m corpusxray.cli ask "What is the current normative state of HTTP caching?" --topic HTTP --docs 40 --check 7234

`--check N` is the machine gate: after the model answers, the index-derived
obsoletes chain for RFC N is compared with the RFC numbers the answer names.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys

from .ask import ask
from .chains import current_chain
from .client import MockClient, SubqClient
from .corpus import DEFAULT_CACHE, build_corpus, estimate_tokens, fetch_index
from .rfcindex import load_index
from .verify import verify_terminal


def load_local_index(refresh=False):
    fetch_index(refresh=refresh)
    path = os.path.join(DEFAULT_CACHE, "rfc-index.txt")
    return path, load_index(path)


def pick_by_topic(index, topic, limit, order="newest"):
    """RFC numbers whose title mentions `topic`, `limit` of them.

    ``order="newest"`` (the default) takes the most recent matches: a question
    about the CURRENT state of a topic is not answered by the oldest documents
    about it. ``order="oldest"`` keeps the historical slice. The result is
    returned in ascending document order, and a non-positive limit selects
    nothing (rather than everything, which is what a bare slice would do).
    """
    if limit <= 0:
        return []
    numbers = [n for n in sorted(index) if topic.lower() in index[n].title.lower()]
    chosen = numbers[-limit:] if order == "newest" else numbers[:limit]
    return sorted(chosen)


def build_parser():
    parser = argparse.ArgumentParser(prog="corpusxray")
    sub = parser.add_subparsers(dest="command", required=True)

    chains = sub.add_parser("chains", help="print the obsoletes chain for one RFC")
    chains.add_argument("rfc", type=int)
    chains.add_argument("--refresh", action="store_true",
                        help="re-download the cached index (backfills the sha256 sidecar)")

    ask_p = sub.add_parser("ask", help="one long-context request over a corpus slice")
    ask_p.add_argument("question")
    ask_p.add_argument("--topic", default=None, help="only RFCs whose title contains this")
    ask_p.add_argument("--docs", type=int, default=20)
    ask_p.add_argument("--order", choices=("newest", "oldest"), default="newest",
                       help="which matching RFCs to take when --topic is used (default: newest)")
    ask_p.add_argument("--check", type=int, default=None, help="RFC whose chain the answer must name")
    ask_p.add_argument("--model", default="subq-savant-latest")
    ask_p.add_argument("--max-tokens", type=int, default=None)
    ask_p.add_argument("--mock", action="store_true")
    ask_p.add_argument("--refresh", action="store_true",
                       help="re-download the cached corpus files (backfills the sha256 sidecars)")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    _, index = load_local_index(refresh=args.refresh)

    if args.command == "chains":
        try:
            path, current = current_chain(index, args.rfc)
        except KeyError:
            print("RFC%d is not in the index" % args.rfc, file=sys.stderr)
            return 2
        print("RFC%d -> %s" % (args.rfc, " -> ".join("RFC%d" % n for n in path)))
        print("current: %s" % ", ".join("RFC%d" % n for n in current))
        return 0

    if args.topic:
        numbers = pick_by_topic(index, args.topic, args.docs, args.order)
    else:
        # numbers[-0:] would be the WHOLE index, so an explicit 0 means "none".
        numbers = sorted(index)[-args.docs:] if args.docs > 0 else []
    if args.check is not None:
        # the documents that decide a verified claim must be in the corpus,
        # otherwise the model is graded on material it never saw
        try:
            path, current = current_chain(index, args.check)
        except KeyError:
            print("RFC%d is not in the index; cannot check it" % args.check, file=sys.stderr)
            return 2
        chain = sorted(set(path + current))
        numbers = sorted(set(numbers) | set(chain))
        print("check chain included: %s" % ", ".join("RFC%d" % n for n in chain), file=sys.stderr)
    if not numbers:
        print("no RFCs matched topic %r" % args.topic, file=sys.stderr)
        return 2
    documents = build_corpus(numbers, refresh=args.refresh)
    tokens = sum(estimate_tokens(text) for _, text in documents)

    print(
        "corpus: %d RFCs (%s) ~%d tokens"
        % (len(documents), ", ".join(d for d, _ in documents[:6]) + (" ..." if len(documents) > 6 else ""), tokens),
        file=sys.stderr,
    )
    # corpus identity: one digest over every document's sha256, so a run is
    # reproducible from its log line alone.
    manifest = "".join(
        "%s:%s\n" % (doc_id, hashlib.sha256(text.encode("utf-8")).hexdigest())
        for doc_id, text in documents
    )
    print("corpus sha256: %s" % hashlib.sha256(manifest.encode("utf-8")).hexdigest(),
          file=sys.stderr)

    if args.mock:
        client = MockClient()
        # hand the mock the index-derived answer so the pipeline runs end to
        # end with no key (plumbing smoke test only -- it proves nothing)
        if args.check is not None:
            _, current = current_chain(index, args.check)
            client.rules = [
                ("QUESTION", "CURRENT: " + ", ".join("RFC%d" % n for n in current))
            ]
        model_name = "mock (not a model)"
    else:
        client = SubqClient(model=args.model)
        if not client.available:
            print("SUBQ_API_KEY not found; use --mock", file=sys.stderr)
            return 2
        model_name = args.model

    answer = ask(client, documents, args.question, max_tokens=args.max_tokens)
    print("model: %s" % model_name)
    print()
    print(answer)

    if args.check is not None:
        verdict = verify_terminal(index, args.check, answer)
        print()
        print("## verification (machine gate)")
        print("- chain from RFC%d: %s" % (verdict["start"], " -> ".join("RFC%d" % n for n in verdict["path"])))
        print("- expected current: %s" % ", ".join("RFC%d" % n for n in verdict["expected_current"]))
        print("- CURRENT line parsed as: %s" % (", ".join("RFC%d" % n for n in verdict["declared"]) if verdict["declared"] is not None else "none"))
        print("- RFCs mentioned anywhere: %s" % (", ".join("RFC%d" % n for n in verdict["mentioned"]) or "none"))
        print("- **%s** (%s)" % ("PASS: the CURRENT line matches the index" if verdict["ok"] else "FAIL", verdict["reason"]))
        if verdict["stale_mentioned"]:
            print("- note: also mentions obsoleted %s (legitimate as history, not as 'current')"
                  % ", ".join("RFC%d" % n for n in verdict["stale_mentioned"]))
        return 0 if verdict["ok"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
