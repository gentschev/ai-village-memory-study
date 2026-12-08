"""Identifier candidates (added 2026-11-28, approved by Greg).
Memories track items by short identifiers ("EX-541", "A.355", "#262", commit hashes, file names). A shared
identifier barely moves a whole-line character score, and sentence embeddings tend to ignore it, so the
candidate stage misses lines that carry the same item. This module pulls new lines that share an exact
identifier with the old line. It matches token SHAPE (letters mixed with digits, #numbers, hex hashes, file
names), never words chosen to stand for a concept.

An identifier is a token that is one of:
- letters and digits mixed (EX-541, A.355, B1796, k266, v3.2, gpt51), excluding plain quantities with a
  unit suffix (50s, 9am, 3rd, 12px, 2x, 1e-9);
- '#' followed by digits (#262, #15);
- a hex string of 7 or more characters containing a digit and a letter (266c704);
- a file name or path with an extension (prim_r.py, docs/GUARDRAILS.md).
Matching is case-sensitive on the token as written, after stripping surrounding punctuation and markup.

id_candidates ranks new lines by the summed rarity of the identifiers they share with the old line
(1 / number of new lines containing that identifier), so a line sharing a rare identifier outranks one
sharing a common one."""
import re

TOKEN = re.compile(r"#\d+|[A-Za-z0-9_][A-Za-z0-9_.\-/]*[A-Za-z0-9_]")
UNIT = re.compile(r"\d+(\.\d+)?(s|m|h|d|k|x|am|pm|st|nd|rd|th|px|ms|gb|mb|kb|tb|min|hr|hrs|e-?\d+)", re.I)
FILE = re.compile(r"[\w./\-]+\.(py|md|json|jsonl|csv|html|js|ts|c|txt|yaml|yml|log|sh|toml|pdf)")
HEX = re.compile(r"[0-9a-f]{7,40}")


def identifiers(text):
    out = set()
    for t in TOKEN.findall(text):
        t = t.strip("._-/")
        if len(t) < 3 and not t.startswith("#"):
            continue
        if t.startswith("#") and t[1:].isdigit():
            out.add(t)
        elif FILE.fullmatch(t):
            out.add(t)
        elif HEX.fullmatch(t) and any(c.isdigit() for c in t) and any(c.isalpha() for c in t):
            out.add(t)
        elif any(c.isalpha() for c in t) and any(c.isdigit() for c in t) and not UNIT.fullmatch(t):
            out.add(t)
    return out


def id_candidates(line, new, k=8):
    """new: iterable of (pos, text, ...). Returns up to k positions, best first, and the shared identifiers."""
    want = identifiers(line)
    if not want:
        return [], []
    ids = [(x[0], identifiers(x[1]) & want) for x in new]
    df = {i: sum(1 for _, s in ids if i in s) for i in want}
    sc = [(sum(1 / df[i] for i in s), p) for p, s in ids if s]
    shared = sorted(i for i in want if df[i])
    return [p for _, p in sorted(sc, key=lambda x: (-x[0], x[1]))[:k]], shared
