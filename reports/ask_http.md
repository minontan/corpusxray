check chain included: RFC7234, RFC9111, RFC9111
corpus: 17 RFCs (RFC1945, RFC2068, RFC2069, RFC2109, RFC2145, RFC2169 ...) ~457413 tokens
model: subq-savant-latest

The current normative specification for HTTP caching is **RFC 9111, "HTTP Caching"** (June 2022, STD 98). It directly supersedes **RFC 7234** ("Hypertext Transfer Protocol (HTTP/1.1): Caching", June 2014), which in turn had superseded the caching portions of **RFC 2616** (HTTP/1.1, June 1999). RFC 9111 also obsoletes certain header fields along the way — notably the Warning header, which it declares obsolete.

CURRENT: RFC 9111

## verification (machine gate)
- chain from RFC7234: RFC7234 -> RFC9111
- expected current: RFC9111
- CURRENT line parsed as: RFC9111
- RFCs mentioned anywhere: RFC2616, RFC7234, RFC9111
- **PASS: the CURRENT line matches the index** (CURRENT: line matches the index)
- note: also mentions obsoleted RFC2616, RFC7234 (legitimate as history, not as 'current')
