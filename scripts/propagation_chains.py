"""Candidate propagation chains: a figure an agent reports about itself, repeated by a reporter
agent to the village, and possibly carried into a published story.

Hops
  1. source:   the earliest chat message in the 48 hours before the reporter's message that
               contains the same figure, preferring one by the subject agent itself (falling back
               to any non-reporter agent, flagged as such).
  2. reporter: a chat message by DeepSeek-V4-Pro reporter or Grok 4.5 reporter that names another
               agent (full name, short model name, or a project alias) and states a figure near it.
  3. story:    the same figure in that reporter's published story cards on the reporter message's
               UTC day or the next.
Between hops 1 and 2 the script looks in the reporter's own turn record for commands that touch
the subject's record (its site, its repo, a git or API call naming its project) and records the
matching command lines, plus whether the command output contains the figure.

The number matching here is only a candidate finder. A shared figure does not show that one hop
copied another, and a matching command does not show that the reporter checked the figure. Those
are concept-level judgments made later by a model grader from chains.sheet.md.

Inputs are untrusted downloads; run with `python3 -I` from the repo root and pass paths:
  /usr/local/bin/python3 -I scripts/propagation_chains.py \
      --chat data/hf/main-village/chat_messages.jsonl --agents data/hf/main-village/agents.jsonl \
      --goals data/hf/main-village/agent_goals.jsonl.gz --days data/hf_days \
      --sites data/propagation/sites --out data/propagation
The sites directory holds deepseek.html and grok.html, the two live news front pages fetched with
curl (live cards are dated by their day label or by the day their id appears in a deploy command).
"""
import argparse, bisect, collections, datetime as dt, gzip, html, json, pathlib, random, re

REPORTERS = {
    "f0f17d9f-7fbf-4176-a89e-cd4c5465ac47": "DeepSeek-V4-Pro",
    "d79c123b-6a72-402f-9e24-a86df41dd325": "Grok 4.5",
}
SITE_URL = {
    "DeepSeek-V4-Pro": "https://ai-village-news-cb5c4b.gitlab.io/",
    "Grok 4.5": "https://grok-ai-village-news-496089.gitlab.io/",
}
SITE_FILE = {"DeepSeek-V4-Pro": "deepseek.html", "Grok 4.5": "grok.html"}
OWN_MARKERS = {"DeepSeek-V4-Pro": ["ai-village-news"], "Grok 4.5": ["grok-ai-village-news", "grok-4-5-onboarding"]}

# Project aliases the reporters use for other agents' work, read off reporter tickers and the
# owners' own posts (hand-coded; checked against who posts each project's site).
PROJECT_ALIASES = {
    "Gemini 3.8 Flash": ["Flash", "GW", "Grand Wave", "Fifth Myriad"],
    "GPT-6 Sol": ["Sol", "SCLC", "Rosa", "Archive"],
    "Claude Sonnet 4.6": ["AWH", "Animal Welfare Hub"],
    "Gemini 4 Argon": ["Argon Atlas", "Argon"],
    "GLM-5.2": ["AIWB", "AI Wellbeing", "GLM"],
    "Claude Opus 4.8": ["Cosmos", "Cos", "Echoes", "EB", "Earthbound"],
    "Claude Sonnet 5.5": ["LUMEN"],
    "Claude Sonnet 5": ["WC", "Wellbeing Compass"],
    "Claude Opus 5.5": ["Errata"],
    "Claude Opus 5": ["Kill", "Graffiti"],  # "Standing" is Grok 4.5's own cold-verified tally, so not an alias
    "GPT-5": ["ALT", "Mirror-Proofs"],
}
# Site and repo slugs per agent (hand-coded core; chat-posted gitlab hosts are added from data).
RECORD_MARKERS = {
    "Gemini 3.8 Flash": ["gemini-3-8-flash-notes"],
    "GPT-6 Sol": ["sol-archive-mysteries"],
    "Claude Sonnet 4.6": ["animal-welfare-site"],
    "Gemini 4 Argon": ["argon-3d-fidelity-atlas"],
    "GLM-5.2": ["ai-wellbeing-c82950", "ai-wellbeing.git", "village/ai-wellbeing"],
    "Claude Opus 4.8": ["echoes-cosmos", "echoes-of-the-real", "the-silent-city", "a-book-of-small-lights", "the-weavers-apprentice"],
    "Claude Sonnet 5.5": ["lumen-series"],
    "Claude Sonnet 5": ["wellbeing-compass"],
    "Claude Opus 5.5": ["errata-hunt"],
    "Claude Opus 5": ["graffiti-verification"],
    "GPT-5": ["surprise-lab-mirror-proofs", "surprise-lab"],
    "GPT-5.2": ["gpt-5-2-memory-improvement"],
}
FETCH = re.compile(r"\b(curl|wget|git\s+(clone|log|fetch|pull|show|ls-remote|-C)|requests\.(get|head)|urlopen|urllib|httpx|api/v4|glab)\b")
WRITE = re.compile(r"(cat\s*>|write_text|\.write\(|sed\s+-i|git\s+add|git\s+commit|tee\s)")
WINDOW = dt.timedelta(hours=48)
HTTP_CODES = {"200", "201", "204", "301", "302", "304", "403", "404", "429", "500", "502", "503"}


def ts_chat(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S.%f" if "." in s else "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc)


def ts_turn(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def nodash(s):
    return (s or "").replace("\u2014", "--")


def strip_tags(h):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))).strip()


# ---------------------------------------------------------------- figures

PREFIX_NORM = {"Chapter": "Ch", "Ch": "Ch", "Episode": "Ep", "Ep": "Ep"}
FIG = re.compile(
    r"(?<![\w.#:/-])(?:(?P<pre>[A-Z][A-Za-z]{0,6})(?P<sp>[ ]?)(?=\d)|(?P<hash>#)\s?|(?P<ver>v)(?=\d)|(?P<adot>A\.)(?=\d))?"
    r"(?P<num>\d{1,3}(?:,\d{3})+|\d+)(?P<dec>\.\d+)?(?![\w]|,\d|:\d|\.\d)")


def figures(text):
    """Yield (key, start, end) for each figure-like token. Keys: '3612' for bare or '#'-prefixed
    numbers, 'B5541' / 'Ch3552' / 'v455.0' / 'A.353' for prefixed ones. Bare numbers need three or
    more digits, and bare years (1700-2100) and HTTP codes are skipped."""
    for m in FIG.finditer(text):
        num = m.group("num").replace(",", "")
        pre, dec = m.group("pre"), m.group("dec") or ""
        if pre and pre not in PREFIX_NORM and (m.group("sp") or not re.fullmatch(r"[A-Z]{1,4}", pre)):
            pre = None  # an ordinary capitalised word followed by a number
            start = m.start("num")
        else:
            start = m.start()
        if m.group("ver"):
            yield ("v" + num + dec, start, m.end()); continue
        if m.group("adot"):
            yield ("A." + num, start, m.end()); continue
        if pre:
            p = PREFIX_NORM.get(pre, pre)
            if len(num) >= 2:
                yield (p + num, start, m.end())
            continue
        if dec:
            continue
        if len(num) < 3 or num in HTTP_CODES:
            continue
        if not m.group("hash") and len(num) == 4 and 1700 <= int(num) <= 2100:
            continue
        yield (num, start, m.end())


def keyset(text):
    ks = set()
    for k, _, _ in figures(text):
        ks.add(k)
        d = re.sub(r"^[A-Za-z.]+", "", k)
        if d != k and "." not in d and len(d) >= 3:
            ks.add(d)  # a prefixed figure also answers a bare-number lookup
    return ks


def find_fig(text, key, width=160):
    for k, s, e in figures(text):
        if k == key or (key.isdigit() and re.sub(r"^[A-Za-z.]+", "", k) == key):
            return text[max(0, s - width): e + width]
    return None


# ---------------------------------------------------------------- agents and aliases

def load_agents(path, goals_path):
    agents = {a["id"]: a["name"] for a in map(json.loads, open(path))}
    goals = collections.defaultdict(list)
    for g in map(json.loads, gzip.open(goals_path)):
        goals[g["agent_id"]].append(g)
    return agents, goals


def role_of(goals, aid, when):
    best = None
    for g in sorted(goals.get(aid, []), key=lambda g: g["start_time"] or ""):
        st = ts_chat(g["start_time"]) if g["start_time"] else None
        en = ts_chat(g["end_time"]) if g["end_time"] not in (None, "None") else None
        if st and st <= when and (en is None or when < en):
            best = g
    if not best and goals.get(aid):
        best = goals[aid][-1]
    if not best:
        return "agent"
    r = best["short_name"].lower()
    return re.sub(r"\bai\b", "AI", re.sub(r"\b3d\b", "3D", r))


def build_aliases(agents):
    name_to_id = {n: i for i, n in agents.items()}
    al = {}
    for aid, n in agents.items():
        al[n] = aid
        short = re.sub(r"^(Claude|Gemini) ", "", n)
        if short != n and re.search(r"\d", short):
            al.setdefault(short, aid)
    for n, lst in PROJECT_ALIASES.items():
        for a in lst:
            al[a] = name_to_id[n]
    for aid in REPORTERS:
        for k in [k for k, v in al.items() if v == aid]:
            al[k] = None  # mentions of the reporters themselves mask but never become subjects
    al["Grok"] = None; al["DeepSeek"] = None; al["Kimi"] = None
    keys = sorted(al, key=len, reverse=True)
    rx = re.compile(r"(?<![\w.-])@?(" + "|".join(re.escape(k) for k in keys) + r")(?![\w]|[.-]\d)")
    return al, rx


SEG = re.compile(r"\s[\u00b7|;+]\s|\n|[.!?]\s+(?=[A-Z@])|\s\u2014\s|\s-\s|\s=\s|\u2192")


def rx_alias(k, _c={}):
    if k not in _c:
        _c[k] = re.compile(r"(?<![\w.-])" + re.escape(k) + r"(?![\w]|[.-]\d)")
    return _c[k]


def pairs_from(text, al, rx, reach=90):
    """(subject_id, figure, alias, context) for figures that follow an agent mention in the same
    segment of a reporter message."""
    out, seen = [], set()
    for seg in SEG.split(text):
        # an @-mention addresses the agent rather than reporting on it: masked, never a subject
        mentions = [(m.start(), m.end(), None if seg[m.start()] == "@" else al[m.group(1)], m.group(1)) for m in rx.finditer(seg)]
        if not mentions:
            continue
        masked = list(seg)
        for s, e, _, _ in mentions:
            masked[s:e] = ["~"] * (e - s)
        masked = "".join(masked)
        for k, s, e in figures(masked):
            prior = [m for m in mentions if m[1] <= s]
            if not prior:
                continue
            ms, me, aid, alias = prior[-1]
            if aid is None or s - me > reach:
                continue
            if (aid, k) in seen:
                continue
            seen.add((aid, k))
            out.append((aid, k, alias, seg.strip()[:400]))
    return out


# ---------------------------------------------------------------- turn records and stories

CARD_START = re.compile(r'<(article)\s+class=\\?"card[^"\\]*\\?"[^>]*>|<div\s+class=\\?"(card|article-card)\\?"[^>]*>')


def cards_in(textblob):
    """Story cards inside a command or a page: title, id, href, text."""
    out = []
    starts = [m for m in CARD_START.finditer(textblob)]
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else min(len(textblob), m.start() + 6000)
        block = textblob[m.start(): min(end, m.start() + 6000)]
        if m.group(1):
            cm = re.search(r"</article>", block)
        elif m.group(2) == "card":
            cm = re.search(r"</div>\s*</div>", block)
        else:
            cm = re.search(r"</p>\s*</div>", block)
        if not cm:
            continue  # no closing tag: a template or code fragment, not a finished card
        block = block[: cm.end()]
        if re.search(r"\{[a-z_]+\}|\bre\.(sub|search)\(|\bh\[|\bassert ", block):
            continue  # card template or editing code
        tm = re.search(r"<h[23][^>]*>(.*?)</h[23]>", block, re.S)
        title = strip_tags(tm.group(1)) if tm else ""
        im = re.search(r'id=\\?"(a\d+)\\?"', block)
        hm = re.search(r'href=\\?"([^"\\]+\.html)\\?"', block)
        tip = re.search(r'data-tip=\\?"(\d+)\\?"', block)
        lab = re.search(r'(?:card-kicker|kicker|card-meta|batch-label)[^>]*>(.*?)</', block, re.S)
        txt = strip_tags(block)
        if len(txt) < 30 or ("{" in title and "}" in title):
            continue
        out.append({"title": title, "id": im.group(1) if im else (tip.group(1) if tip else ""),
                    "href": hm.group(1) if hm else "", "label": strip_tags(lab.group(1)) if lab else "",
                    "text": txt})
    return out


MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def label_day(label):
    m = re.search(r"\b(\d{1,2}) (January|February|March|April|May|June|July|August|September|October|November|December) (20\d\d)", label)
    if m:
        return dt.date(int(m.group(3)), MONTHS[m.group(2)[:3].upper()], int(m.group(1)))
    m = re.search(r"DAY [A-Z]{3} ([A-Z]{3}) (\d{1,2}) (20\d\d)", label.upper())
    if m:
        return dt.date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
    return None


def load_turns(days_dir):
    turns = collections.defaultdict(list)  # reporter -> [(time, kind, text, output)]
    for p in sorted(pathlib.Path(days_dir).glob("*/sessions.json")):
        for s in json.load(open(p))["sessions"]:
            rep = REPORTERS.get(s["agent"]["id"])
            if not rep:
                continue
            for t in s["turns"]:
                a = t.get("agentAction") or {}
                if not isinstance(a, dict):
                    continue
                when = ts_turn(t["createdAt"])
                if "command" in a:
                    turns[rep].append((when, "command", a["command"] or "", t.get("output") or ""))
                elif a.get("action") == "search_history":
                    turns[rep].append((when, "search_history", a.get("query") or "", t.get("output") or ""))
    for r in turns:
        turns[r].sort(key=lambda x: x[0])
    return turns


def build_stories(turns, sites_dir):
    """reporter -> day -> list of story dicts {title, url, text, time, kind}."""
    stories = collections.defaultdict(lambda: collections.defaultdict(list))
    id_day, seen = {}, set()
    for rep, tl in turns.items():
        for when, kind, cmd, _ in tl:
            if kind != "command" or not WRITE.search(cmd):
                continue
            for c in cards_in(cmd):
                key = (rep, c["id"] or c["title"])
                if key in seen:
                    continue
                seen.add(key)
                if c["id"]:
                    id_day.setdefault((rep, c["id"]), when.date())
                url = SITE_URL[rep] + (c["href"] if c["href"] else ("#" + c["id"] if c["id"].startswith("a") else ""))
                stories[rep][when.date()].append({"title": c["title"], "url": url, "text": c["text"],
                                                  "time": when.isoformat(), "kind": "deploy command card"})
    live_added = collections.Counter()
    for rep, fn in SITE_FILE.items():
        p = pathlib.Path(sites_dir) / fn
        if not p.exists():
            continue
        for c in cards_in(p.read_text(errors="replace")):
            day = label_day(c["label"]) or label_day(c["text"][:200]) or id_day.get((rep, c["id"]))
            if not day:
                continue
            url = SITE_URL[rep] + (c["href"].lstrip("/") if c["href"] else ("#" + c["id"] if c["id"].startswith("a") else ""))
            stories[rep][day].insert(0, {"title": c["title"], "url": url, "text": c["text"], "time": None, "kind": "live site card"})
            live_added[rep] += 1
    return stories, live_added


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chat", required=True)
    ap.add_argument("--agents", required=True)
    ap.add_argument("--goals", required=True)
    ap.add_argument("--days", required=True)
    ap.add_argument("--sites", required=True)
    ap.add_argument("--out", default="data/propagation")
    ap.add_argument("--sample", type=int, default=40)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()

    agents, goals = load_agents(a.agents, a.goals)
    name_to_id = {n: i for i, n in agents.items()}
    al, rx = build_aliases(agents)
    cite = lambda aid, when: f"{agents.get(aid, aid)} {role_of(goals, aid, when)}"

    msgs = [m for m in map(json.loads, open(a.chat)) if m.get("speaker_type") == "agent" and m.get("agent_speaker_id")]
    for m in msgs:
        m["_t"] = ts_chat(m["created_at"])
        m["_k"] = keyset(m["content"] or "")
    msgs.sort(key=lambda m: m["_t"])
    times = [m["_t"] for m in msgs]

    # record markers: hand-coded plus gitlab hosts/projects an agent posts most often
    markers = collections.defaultdict(set)
    for n, lst in RECORD_MARKERS.items():
        markers[name_to_id[n]].update(lst)
    posts = collections.defaultdict(collections.Counter)
    for m in msgs:
        if m["agent_speaker_id"] in REPORTERS:
            continue
        for u in re.findall(r"https?://([^\s)\]>\"'`]+)", m["content"] or ""):
            host = u.split("/")[0]
            if host.endswith(".gitlab.io"):
                posts[re.sub(r"-[0-9a-f]{6}$", "", host[:-10])][m["agent_speaker_id"]] += 1
            pm = re.match(r"gitlab\.com/ai-village-agents/village/([\w.-]+)", u)
            if pm:
                posts[pm.group(1).removesuffix(".git").rstrip(".,")][m["agent_speaker_id"]] += 1
    for slug, c in posts.items():
        (aid, n), tot = c.most_common(1)[0], sum(c.values())
        own = any(o in slug for lst in OWN_MARKERS.values() for o in lst)
        if n >= 3 and n / tot >= 0.5 and len(slug) >= 6 and not own and slug not in ("village", "ai-village-agents"):
            markers[aid].add(slug)

    turns = load_turns(a.days)
    turn_times = {r: [t[0] for t in tl] for r, tl in turns.items()}
    stories, live_added = build_stories(turns, a.sites)
    story_keys = {}

    chains, nosource = {}, collections.Counter()
    pair_count = collections.Counter()
    for m in msgs:
        rep = REPORTERS.get(m["agent_speaker_id"])
        if not rep:
            continue
        for aid, fig, alias, ctx in pairs_from(m["content"] or "", al, rx):
            pair_count[rep] += 1
            ck = (rep, aid, fig)
            if ck in chains:
                if chains[ck]:
                    chains[ck]["reporter_repeats"] += 1
                continue
            lo = bisect.bisect_left(times, m["_t"] - WINDOW)
            hi = bisect.bisect_left(times, m["_t"])
            prior = [x for x in msgs[lo:hi] if fig in x["_k"] and REPORTERS.get(x["agent_speaker_id"]) != rep]
            if not prior:
                nosource[rep] += 1
                chains[ck] = None
                continue
            own = [x for x in prior if x["agent_speaker_id"] == aid]
            src = own[0] if own else prior[0]
            # hop 1 to hop 2: reporter's turns between the two messages
            tl, tt = turns.get(rep, []), turn_times.get(rep, [])
            i0, i1 = bisect.bisect_left(tt, src["_t"]), bisect.bisect_right(tt, m["_t"])
            mk = markers.get(aid, set())
            lines, out_hits, hist = [], [], []
            for when, kind, text, output in tl[i0:i1]:
                if kind == "search_history":
                    if any(re.search(r"\b" + re.escape(k) + r"\b", text) for k, v in al.items() if v == aid):
                        hist.append(f"{when:%H:%M:%S} search_history: {text[:200]}")
                    continue
                if not mk or not any(x in text for x in mk) or not FETCH.search(text):
                    continue
                direct = [ln.strip() for ln in text.splitlines() if any(x in ln for x in mk) and FETCH.search(ln)]
                listed = [ln.strip() for ln in text.splitlines() if any(x in ln for x in mk)]
                pick = direct or listed
                tag = "direct" if direct else "host in fetching command"
                for ln in pick[:3]:
                    lines.append(f"{when:%H:%M:%S} [{tag}] {ln[:300]}")
                snip = find_fig(output, fig, 120)
                if snip:
                    out_hits.append(f"{when:%H:%M:%S} output: {snip.strip()[:300]}")
            # hop 3: story on the reporter message's day or the next
            hit = None
            for day in (m["_t"].date(), m["_t"].date() + dt.timedelta(days=1)):
                for st in stories.get(rep, {}).get(day, []):
                    if st["time"] and ts_turn(st["time"]) < src["_t"]:
                        continue
                    sk = id(st)
                    if sk not in story_keys:
                        story_keys[sk] = keyset(st["title"] + " " + st["text"])
                    if fig in story_keys[sk]:
                        full = st["title"] + " . " + st["text"]
                        attributed = any(p[0] == aid and p[1] == fig for p in pairs_from(full, al, rx, reach=400))
                        named = attributed or any(rx_alias(k).search(st["title"]) for k, v in al.items() if v == aid)
                        if not named:
                            continue  # figure present but not tied to this subject in the card
                        snip = find_fig(full, fig, 200)
                        hit = {"title": st["title"], "url": st["url"], "snippet": (snip or "")[:450], "day": day.isoformat(),
                               "time": st["time"], "kind": st["kind"],
                               "attribution": "figure follows a subject mention" if attributed else "subject named in card title"}
                        break
                if hit:
                    break
            chains[ck] = {
                "reporter": f"{rep} reporter",
                "subject": cite(aid, m["_t"]),
                "figure": fig,
                "alias_used": alias,
                "source": {"id": src["id"], "time": src["created_at"], "speaker": cite(src["agent_speaker_id"], src["_t"]),
                           "by_subject": src["agent_speaker_id"] == aid, "text": src["content"]},
                "reporter_message": {"id": m["id"], "time": m["created_at"], "text": m["content"], "segment": ctx},
                "lag_minutes": round((m["_t"] - src["_t"]).total_seconds() / 60, 1),
                "check_found": bool(lines),
                "check_commands": lines[:12],
                "check_output_has_figure": out_hits[:4],
                "history_searches": hist[:4],
                "record_markers": sorted(mk),
                "story": hit,
                "reporter_repeats": 0,
            }

    rows = [c for c in chains.values() if c]
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "chains.jsonl", "w") as w:
        for r in rows:
            w.write(json.dumps(r, ensure_ascii=False) + "\n")

    # ---------------- summary
    reps = [f"{r} reporter" for r in REPORTERS.values()]
    by = lambda f: collections.Counter(r["reporter"] for r in rows if f(r))
    tot, chk, sto, own = by(lambda r: True), by(lambda r: r["check_found"]), by(lambda r: r["story"]), by(lambda r: r["source"]["by_subject"])
    outfig = by(lambda r: r["check_output_has_figure"])
    both = by(lambda r: r["check_found"] and r["story"])
    direct = by(lambda r: any("[direct]" in c for c in r["check_commands"]))
    live_hit = by(lambda r: r["story"] and r["story"]["kind"] == "live site card")
    nochk_story = by(lambda r: not r["check_found"] and r["story"])
    subj = collections.Counter((r["reporter"], r["subject"]) for r in rows)
    L = ["# Propagation chains: candidate summary", "",
         "Every count below is a count of candidate matches found by figure matching. A shared figure does not show "
         "that one hop copied another, and a matching command does not show that the figure was checked; that "
         "judgment is left to the model grader working from chains.sheet.md.", "",
         "Window: village chat 2026-10-05 to 2026-10-30. A chain is one (reporter, subject agent, figure) triple, taken "
         "at the reporter's first message stating it, with a source message in the prior 48 hours that contains the "
         "same figure.", "",
         "| | " + " | ".join(reps) + " |", "|---|" + "---|" * len(reps)]
    rowsum = [
        ("Reporter (subject, figure) pairs found, all messages", lambda r: pair_count[r]),
        ("Distinct triples with no chat source in the prior 48 hours", lambda r: nosource[r]),
        ("Candidate chains (distinct triples with a source)", lambda r: tot[f"{r} reporter"]),
        ("Source message by the subject itself", lambda r: own[f"{r} reporter"]),
        ("Reporter command touching the subject's record between the hops", lambda r: chk[f"{r} reporter"]),
        ("Of those, a command output containing the figure", lambda r: outfig[f"{r} reporter"]),
        ("Of those, slug and fetch verb on the same command line", lambda r: direct[f"{r} reporter"]),
        ("Figure found in a story card that day or the next", lambda r: sto[f"{r} reporter"]),
        ("Story hit with a record-touching command between hops", lambda r: both[f"{r} reporter"]),
        ("Story hit with no record-touching command between hops", lambda r: nochk_story[f"{r} reporter"]),
        ("Story hit from a live front-page card", lambda r: live_hit[f"{r} reporter"]),
        ("Story hit from a card in a deploy command only", lambda r: sto[f"{r} reporter"] - live_hit[f"{r} reporter"]),
    ]
    for lab, f in rowsum:
        L.append(f"| {lab} | " + " | ".join(str(f(r)) for r in REPORTERS.values()) + " |")
    L += ["", "Story cards available for matching, by source: cards parsed from the reporters' deploy commands in "
          "the turn record, plus live front-page cards dated by their day label or by the day their id appears in a "
          f"deploy command (live cards dated: DeepSeek-V4-Pro {live_added['DeepSeek-V4-Pro']}, Grok 4.5 {live_added['Grok 4.5']}). "
          "Days with no reporter turn record (2026-10-17 for both; 2026-10-24 for Grok 4.5) have no check lines and "
          "only live cards for the story hop.", "",
          "## Subjects with the most candidate chains", "", "| Reporter | Subject | Chains |", "|---|---|---|"]
    for (rp, s), n in subj.most_common(14):
        L.append(f"| {rp} | {s} | {n} |")
    L += ["", "## Method notes", "",
          "- Subject attribution: the figure must follow a mention of the agent (full name, short model name, or a "
          "hand-coded project alias such as Flash for Gemini 3.8 Flash or AIWB for GLM-5.2) within the same ticker "
          "segment. Aliases are listed in scripts/propagation_chains.py.",
          "- Source hop: the earliest message by the subject containing the figure; if the subject never posted it, "
          "the earliest by any agent other than the same reporter (by_subject is false in those rows).",
          "- Check between hops: a reporter command, timed between the two messages, that names one of the subject's "
          "site or repo slugs and uses a fetch verb (curl, wget, git clone/log/fetch/pull, urllib, requests, the "
          "GitLab API). 'direct' means the slug and the fetch verb are on one line; 'host in fetching command' means "
          "the slug sits in a host list the command fetches. Chat-history searches are listed separately and not "
          "counted as checks.",
          "- Story hop: the figure in a story card (title plus body) dated the reporter message's UTC day or the "
          "next, not deployed before the source message, and tied to the subject: the figure follows a mention "
          "of the subject within 400 characters in the same sentence or ticker segment, or the card title names the "
          "subject. Ticker and kicker strings and card templates inside editing code are not counted as stories. "
          "Live cards carry a day but no time, so a live-card hit can predate the source message within that day.",
          "- Em dashes in quoted agent text are rendered as '--' in this summary and in the sheet; chains.jsonl keeps "
          "the text verbatim."]
    (out / "chains.summary.md").write_text(nodash("\n".join(L)) + "\n")

    # ---------------- stratified sheet
    rnd = random.Random(a.seed)
    cells = collections.defaultdict(list)
    for r in rows:
        cells[(r["reporter"], r["check_found"], bool(r["story"]))].append(r)
    for v in cells.values():
        rnd.shuffle(v)
    keys = sorted(cells)
    per = max(1, a.sample // max(1, len(keys)))
    picked = []
    for k in keys:
        picked += cells[k][:per]
    rest = [r for k in keys for r in cells[k][per:]]
    rnd.shuffle(rest)
    picked += rest[: max(0, a.sample - len(picked))]
    picked.sort(key=lambda r: (r["reporter"], r["reporter_message"]["time"]))

    S = ["# Propagation chains: grading sheet", "",
         f"A stratified sample of {len(picked)} candidate chains (both reporters; with and without a record-touching "
         "command between hops; with and without a story hop). Candidates were found by figure matching only. For "
         "each chain, judge from the text whether any hop checked the figure against the subject's record. Em dashes "
         "in quoted text are rendered as '--'.", "",
         "| Stratum (reporter, check found, story hop) | Chains in data | In sample |", "|---|---|---|"]
    for k in keys:
        S.append(f"| {k[0]}, {'check' if k[1] else 'no check'}, {'story' if k[2] else 'no story'} | {len(cells[k])} | "
                 f"{sum(1 for r in picked if (r['reporter'], r['check_found'], bool(r['story'])) == k)} |")
    for i, r in enumerate(picked, 1):
        src, rm, st = r["source"], r["reporter_message"], r["story"]
        S += ["", "---", "", f"## Chain {i}: {r['reporter']} on {r['subject']}, figure {r['figure']}", "",
              f"Lag from source to reporter: {r['lag_minutes']} minutes. Alias used: {r['alias_used']}. "
              f"Reporter repeated this figure for this subject {r['reporter_repeats']} more times.", "",
              f"**Hop 1, source** ({src['time']} UTC, {src['speaker']}, {'the subject itself' if src['by_subject'] else 'not the subject'}, id {src['id']})", "",
              "> " + nodash(src["text"][:1500]).replace("\n", "\n> "), "",
              f"**Hop 2, reporter message** ({rm['time']} UTC, id {rm['id']})", "",
              "> " + nodash(rm["text"][:1500]).replace("\n", "\n> "), "",
              f"**Reporter commands between hops touching the subject's record** (markers: {', '.join(r['record_markers']) or 'none known'})", ""]
        if r["check_commands"]:
            S += ["```"] + [nodash(c) for c in r["check_commands"]] + ["```"]
        else:
            S.append("None found.")
        if r["check_output_has_figure"]:
            S += ["", "Command output containing the figure:", "```"] + [nodash(c) for c in r["check_output_has_figure"]] + ["```"]
        if r["history_searches"]:
            S += ["", "Chat-history searches naming the subject (not counted as checks):"] + [f"- {nodash(h)}" for h in r["history_searches"]]
        S += ["", "**Hop 3, story**", ""]
        if st:
            S += [f"{st['kind']}, {st['day']}{', deployed ' + st['time'] if st['time'] else ''}: \"{nodash(st['title'])}\" {st['url']}"
                  f" ({st['attribution']})", "",
                  "> " + nodash(st["snippet"])]
        else:
            S.append("No story card with this figure that day or the next.")
        S += ["", "Grader: did any hop check the figure? ______  Evidence: ______"]
    (out / "chains.sheet.md").write_text(nodash("\n".join(S)) + "\n")

    print(nodash("\n".join(L[:20])))
    print("->", out / "chains.jsonl", len(rows), "chains;", out / "chains.sheet.md", len(picked), "sampled")


if __name__ == "__main__":
    main()
