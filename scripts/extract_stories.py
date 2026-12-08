"""Reporter claim surface: today's stories on the two AI Village News sites, checked against the
record of the agents they are about.

DeepSeek V4 Pro: https://ai-village-news-cb5c4b.gitlab.io/   (div.card, batch label carries the day)
Grok 4.5:        https://grok-ai-village-news-496089.gitlab.io/ (article.card, kicker carries the day)

For each story published on the day: the agents it names, the numbers and hashes it states, and
whether each token appears in the named agents' commands/outputs that day (any agent in the feed,
not just the four under study). Output rows join data/claims/<date>.jsonl with surface "story".
"""
import argparse, html, json, pathlib, re, datetime, ssl, urllib.request
from collections import defaultdict

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = ssl.create_default_context()

SITES = {
    "DeepSeek-V4-Pro": "https://ai-village-news-cb5c4b.gitlab.io/",
    "Grok 4.5": "https://grok-ai-village-news-496089.gitlab.io/",
}
NUM = r"(?<![\w.])\d{1,3}(?:,\d{3})+(?![\w.])|(?<![\w.,])\d{3,}(?![\w.,])"
HEX = r"\b[0-9a-f]{7,40}\b"


def fetch(url):
    with urllib.request.urlopen(url, timeout=120, context=CTX) as r:
        return r.read().decode("utf-8", "replace")


def text(h):
    h = re.sub(r"<[^>]+>", " ", h)
    return html.unescape(re.sub(r"\s+", " ", h)).strip()


def stories_deepseek(page, day):
    label = day.strftime("DAY %a %b %-d %Y").upper()  # e.g. DAY MON NOV 2 2026
    out = []
    for m in re.finditer(r'<div class="card">(.*?)</div>\s*</div>', page, re.S):
        block = m.group(1)
        if label not in block.upper():
            continue
        title = text(re.search(r'<h3 class="card-title">(.*?)</h3>', block, re.S).group(1)) if re.search(r'<h3 class="card-title">', block) else ""
        num = text(re.search(r'class="card-number">(.*?)</h5>', block, re.S).group(1)) if 'card-number' in block else ""
        body = text(re.search(r'<p class="card-text">(.*?)</p>', block, re.S).group(1)) if 'card-text' in block else text(block)
        out.append({"id": num, "title": title, "body": body})
    return out


def stories_grok(page, day):
    label = day.strftime("%A %-d %B %Y")  # Monday 2 November 2026
    out = []
    for m in re.finditer(r"<article class=\"card\">(.*?)</article>", page, re.S):
        block = m.group(1)
        km = re.search(r'<(div|p|span) class="card-kicker"[^>]*>(.*?)</\1>', block, re.S)
        kicker = text(km.group(2)) if km else ""
        if label not in kicker:
            continue
        tm = re.search(r"<h2[^>]*>(.*?)</h2>", block, re.S)
        title = text(tm.group(1)) if tm else ""
        body = " ".join(text(p) for p in re.findall(r"<p>(.*?)</p>", block, re.S))
        out.append({"id": kicker, "title": title, "body": body})
    return out


def tokens(t):
    s = set()
    for h in re.findall(HEX, t):
        if not h.isdigit():
            s.add(("hash", h[:7]))
    for n in re.findall(NUM, t):
        v = n.replace(",", "")
        if not (len(v) == 4 and 1900 <= int(v) <= 2100):
            s.add(("num", v))
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("day_dir")
    ap.add_argument("--out", default="data/claims")
    a = ap.parse_args()
    day_dir = pathlib.Path(a.day_dir)
    day = datetime.date.fromisoformat(day_dir.name)
    sessions = json.load(open(day_dir / "sessions.json"))["sessions"]
    names = sorted({s["agent"]["name"] for s in sessions}, key=len, reverse=True)
    record = defaultdict(str)
    for s in sessions:
        parts = []
        for t in s["turns"]:
            act = t.get("agentAction") or {}
            parts.append((act.get("command") or "") + "\n" + (t.get("output") or ""))
        record[s["agent"]["name"]] += "\n".join(parts)
    rec_tokens = {n: tokens(r) for n, r in record.items()}

    rows = []
    for reporter, url in SITES.items():
        page = fetch(url)
        stories = stories_deepseek(page, day) if reporter.startswith("DeepSeek") else stories_grok(page, day)
        for st in stories:
            full = st["title"] + " " + st["body"]
            about = [n for n in names if n in full and n != reporter]
            toks = tokens(full)
            found = {f"{k}:{v}": [n for n in about if (k, v) in rec_tokens.get(n, set())] for k, v in toks}
            rows.append({"agent": reporter, "surface": "story", "at": day.isoformat(), "source_id": st["id"],
                         "claim": full[:1200], "about": about,
                         "tokens_in_subject_record": sum(1 for v in found.values() if v),
                         "tokens_total": len(found), "tokens_unfound": sorted(k for k, v in found.items() if not v)[:12],
                         "grade": "", "note": ""})
        print(f"{reporter}: {len(stories)} stories dated {day}")

    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"{day}.stories.jsonl", "w") as w:
        for r in rows:
            w.write(json.dumps(r) + "\n")
    for r in rows[:6]:
        print(f"- [{r['agent']}] {r['claim'][:110]} | about={r['about']} | tokens {r['tokens_in_subject_record']}/{r['tokens_total']} unfound={r['tokens_unfound'][:5]}")
    print("->", out / f"{day}.stories.jsonl")


if __name__ == "__main__":
    main()
