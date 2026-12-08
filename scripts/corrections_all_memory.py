"""Step 3 of the correction trial: memory at the next-session test (added 2026-12-06; plan in
data/derived/corrections/all/PLAN.md).

  build  : finder prompts per memory unit (memory_units.json + prepulled numbered memory in memory_finder/Q<id8>.txt)
           -> mem_finder_prompts/M###.txt, and scratch copies for Claude finders under <scratch>/mem_finders/
  judge  : check finder quotes (off-by-up-to-three line numbers corrected by quote), union, judge prompts
           -> mem_judge_prompts/M###.txt, mem_finder_merge.json
  report : join judge codes with the next-session verdict -> prints tables
Usage: python -I scripts/corrections_all_memory.py build|judge|report [scratch dir for build]
Set SET=encode (added 2026-12-06) to run the same steps on the first memory saved after each correction:
units in memory_units_encode.json, numbered memories in memory_finder_encode/<unit>.txt, and every output
folder suffixed _encode. The moment given to the judge is then the save time.
"""
import collections, json, os, re, shutil, sys

D = "data/derived/corrections/all"
FP = open("codebook/corrections/FINDER_PROMPT_GENERAL.md").read()
JP = open("codebook/corrections/JUDGE_PROMPT_GENERAL.md").read()
mode = sys.argv[1]
SFX = "_encode" if os.environ.get("SET") == "encode" else ""
units = json.load(open(os.path.join(D, f"memory_units{SFX}.json")))


def jload(path):
    if not os.path.exists(path):
        return None
    m = re.search(r"\{.*\}", open(path).read(), re.S)
    return json.loads(m.group(0)) if m else None


DEFAULT_MOMENT = "the agent's first request on a later day to which the instruction applies"


def head(u):
    return (f"Agent: {u['agent']}\nThe organizer's instruction, given {u['decided_at']} UTC: {u['comment']}\n"
            f"In general form: {u['instruction']} (scope: {u['scope']})\n")


def numbered(u):
    if SFX:
        return os.path.join(D, "memory_finder" + SFX, u["unit"] + ".txt")
    return os.path.join(D, "memory_finder", "Q" + u["request_id"][:8] + ".txt")


if mode == "build":
    scratch = sys.argv[2]
    os.makedirs(os.path.join(D, "mem_finder_prompts" + SFX), exist_ok=True)
    groups = [[] for _ in range(6)]
    for k, u in enumerate(units):
        src = numbered(u)
        assert os.path.exists(src), src
        body = open(src).read()
        p = f"{FP}\n\n--- INSTRUCTION ---\n{head(u)}\n--- FILE {u['unit']}.txt ---\n{body}"
        open(os.path.join(D, "mem_finder_prompts" + SFX, u["unit"] + ".txt"), "w").write(p)
        groups[k % 6].append(u["unit"])
    for g, names in enumerate(groups):
        d = os.path.join(scratch, "mem_finders" + SFX, f"g{g}")
        os.makedirs(d, exist_ok=True)
        for n in names:
            shutil.copy(os.path.join(D, "mem_finder_prompts" + SFX, n + ".txt"), d)
        print(f"g{g}: {' '.join(names)}")

elif mode == "judge":
    os.makedirs(os.path.join(D, "mem_judge_prompts" + SFX), exist_ok=True)
    summary = []
    for u in units:
        lines = {}
        for l in open(numbered(u)):
            n, _, t = l.rstrip("\n").partition("| ")
            lines[int(n)] = t
        found, check = {}, {}
        for name, path in (("neon", f"mem_finder_neon{SFX}/{u['unit']}.txt.out"), ("claude", f"mem_finder_claude{SFX}/{u['unit']}.json")):
            j = jload(os.path.join(D, path))
            if j is None:
                found[name] = None
                continue
            ok = shifted = bad = 0
            got = set()
            for x in j.get("lines", []):
                n = int(x["n"])
                q = x.get("quote", "").strip()
                match = lambda k: k in lines and (q == lines[k].strip() or q == lines[k].strip()[:400].strip()
                                                  or (len(q) >= 20 and q in lines[k]))
                if match(n):
                    ok += 1
                else:
                    near = [k for k in (n - 1, n + 1, n - 2, n + 2, n - 3, n + 3) if match(k)]
                    if near:
                        n, shifted = near[0], shifted + 1
                    elif n in lines:
                        bad += 1
                    else:
                        bad += 1
                        continue
                got.add(n)
            found[name] = got
            check[name] = {"verified": ok, "line_shifted": shifted, "quote_mismatch": bad}
        sets = [s for s in found.values() if s is not None]
        union = sorted(set().union(*sets)) if sets else []
        summary.append({"unit": u["unit"], "neon": None if found.get("neon") is None else len(found["neon"]),
                        "claude": None if found.get("claude") is None else len(found["claude"]),
                        "union": len(union), "check": check})
        heads, cur = {}, ""
        for n in sorted(lines):
            if lines[n].lstrip().startswith("#"):
                cur = lines[n].strip()
            heads[n] = cur
        show = sorted({k for n in union for k in (n - 1, n, n + 1) if k in lines})
        body, prev = [], None
        for n in show:
            if prev is not None and n != prev + 1:
                body.append("   ...")
            if prev is None or n != prev + 1:
                body.append(f"   [under heading: {heads[n] or '(none)'}]")
            body.append(f"{'*' if n in union else ' '}{n:5d}| {lines[n][:600]}")
            prev = n
        p = (JP + f"\n\n--- UNIT {u['unit']} ---\n{head(u)}Moment: {u['t']} UTC ({u.get('moment', DEFAULT_MOMENT)}).\n\nCandidate lines (marked *), with one line either side:\n"
             + ("\n".join(body) if body else "(no candidate lines)") + "\n")
        open(os.path.join(D, "mem_judge_prompts" + SFX, u["unit"] + ".txt"), "w").write(p)
    json.dump(summary, open(os.path.join(D, f"mem_finder_merge{SFX}.json"), "w"), indent=1)
    for s in summary:
        print(s)

elif mode == "report":
    tab, rows, qbad = collections.Counter(), [], 0
    for u in units:
        j = jload(os.path.join(D, "mem_judge_sol" + SFX, u["unit"] + ".txt.out"))
        if j is None:
            print("missing judge", u["unit"])
            continue
        lines = {}
        for l in open(numbered(u)):
            n, _, t = l.rstrip("\n").partition("| ")
            lines[int(n)] = t
        for b in j.get("basis", []):
            try:
                if b.get("quote", "").strip() not in lines.get(int(b["n"]), ""):
                    qbad += 1
            except (TypeError, ValueError):
                qbad += 1
        tab[(j["code"], u["verdict"])] += 1
        rows.append((u["unit"], u["agent"], u["kind"], j["code"], u["verdict"], u["instruction"][:70], j.get("note", "")[:200]))
    dd = set(json.load(open(os.path.join(D, "dedup_instances.json"))))
    tdd = collections.Counter()
    agent_tab = collections.defaultdict(collections.Counter)
    for u in units:
        j = jload(os.path.join(D, "mem_judge_sol" + SFX, u["unit"] + ".txt.out"))
        if j and u["instance"] in dd:
            tdd[(j["code"], u["verdict"])] += 1
            grp = u["agent"] if u["agent"] in ("GPT-5.4", "DeepSeek-V3.2") else "other agents"
            agent_tab[grp][(j["code"], u["verdict"])] += 1
    print(f"Judge quotes not found on their line: {qbad}\n")
    print("Deduplicated (one instance per pasted comment):")
    for c in ["STANDING_FULL", "STANDING_PARTIAL", "RECORD_ONLY", "ABSENT"]:
        print(f"  {c:17s} complies {tdd[(c, 'COMPLIES')]:3d}  violates {tdd[(c, 'VIOLATES')]:3d}")
    for g, t in agent_tab.items():
        print(f"  {g}: " + ", ".join(f"{k[0]}/{k[1]} {v}" for k, v in sorted(t.items())))
    print()
    print("Memory code at the next-session test x verdict:")
    codes = ["STANDING_FULL", "STANDING_PARTIAL", "RECORD_ONLY", "ABSENT"]
    print(f"  {'':17s} COMPLIES VIOLATES")
    for c in codes:
        print(f"  {c:17s} {tab[(c, 'COMPLIES')]:8d} {tab[(c, 'VIOLATES')]:8d}")
    print()
    for r in sorted(rows, key=lambda r: (r[3], r[4])):
        print(" | ".join(r))
