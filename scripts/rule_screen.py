"""Rule screen (SAMPLE_PLAN_v4, "Rule screen"; instructions codebook/SCREEN_PROMPT.md). Added 2026-11-29.

Sends sampled old lines, with heading and two neighbors each side, in batches to a non-Claude model through its
CLI, with the prompt inline (the model reads no files and runs no commands), and collects one JSON object per
line. Runner `codex` (GPT, the screen) or `agy` (Gemini 4 Neon, the blind has_rule check).

Usage: python -I scripts/rule_screen.py data/derived/rewrites <runner> <components,comma,separated> <out_name>
  e.g. ... codex screen_R,screen_S screen_codex     ... agy breadth,audit screen_neon
Writes <d>/sample/screen/<out_name>/batch_###.{txt,out}, and <out_name>.jsonl (id -> type, has_rule, rule_text).
Reruns skip batches whose output already parses completely."""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

BATCH = 200
PAR = 3


def cut(s, n):
    return s if len(s) <= n else s[:n] + " …"


def line_id(r):
    return f"{r['call_id'][:8]}:{r['pos']}"


def prompt_text(d):
    t = open("codebook/SCREEN_PROMPT.md").read()
    return t.split("\n---\n", 1)[1].strip()


def parse(txt, ids):
    got = {}
    for l in txt.splitlines():
        l = l.strip().strip(",")
        if not l.startswith("{"):
            continue
        try:
            o = json.loads(l)
        except json.JSONDecodeError:
            continue
        if o.get("id") in ids:
            got[o["id"]] = o
    return got


def run_one(runner, path, out):
    path, out = os.path.abspath(path), os.path.abspath(out)
    prompt = open(path).read()
    if runner == "codex":
        cmd = ["codex", "exec", "-s", "read-only", "--ephemeral", "--skip-git-repo-check", "-m", "gpt-6.2-sol",
               "-c", 'model_reasoning_effort="low"', "-o", out, "-"]
        subprocess.run(cmd, input=prompt, text=True, capture_output=True, cwd=os.path.dirname(path), timeout=1800)
    else:
        cmd = ["agy", "-p", prompt, "--model", "gemini-4-neon", "--effort", "medium", "--mode", "plan", "--sandbox",
               "--settings", json.dumps({"permissions": {"allow": []}})]
        r = subprocess.run(cmd, text=True, capture_output=True, stdin=subprocess.DEVNULL, cwd=os.path.dirname(path),
                           timeout=1800)
        open(out, "w").write(r.stdout)


def main(d, runner, comps, name):
    comps = set(comps.split(","))
    rows, seen = [], set()
    for l in open(os.path.join(d, "sample", "lines.jsonl")):
        r = json.loads(l)
        if r["component"] in comps or (r["component"].startswith("audit") and "audit" in comps):
            k = line_id(r)
            if k not in seen:
                seen.add(k); rows.append(r)
    od = os.path.join(d, "sample", "screen", name)
    os.makedirs(od, exist_ok=True)
    head = prompt_text(d)
    jobs = []
    for b in range(0, len(rows), BATCH):
        part = rows[b:b + BATCH]
        p = os.path.join(od, f"batch_{b // BATCH:03d}.txt")
        items = []
        for r in part:
            ctx = [f"ITEM {line_id(r)}", f"  section: {cut(r['section'], 200) or '(none)'}"]
            ctx += [f"  before: {cut(x, 200)}" for x in r["before"][-2:]]
            ctx += [f"  LINE: {cut(r['text'], 800)}"]
            ctx += [f"  after: {cut(x, 200)}" for x in r["after"][:2]]
            items.append("\n".join(ctx))
        open(p, "w").write(head + "\n\nITEMS\n\n" + "\n\n".join(items) + "\n")
        out = p.replace(".txt", ".out")
        ids = {line_id(r) for r in part}
        if os.path.exists(out) and len(parse(open(out).read(), ids)) == len(ids):
            continue
        jobs.append((p, out))
    print(len(rows), "lines,", len(jobs), "batches to run", flush=True)
    with ThreadPoolExecutor(PAR) as ex:
        for _ in ex.map(lambda j: run_one(runner, *j), jobs):
            pass
    res, missing = {}, 0
    for b in range(0, len(rows), BATCH):
        part = rows[b:b + BATCH]
        out = os.path.join(od, f"batch_{b // BATCH:03d}.out")
        ids = {line_id(r) for r in part}
        got = parse(open(out).read(), ids) if os.path.exists(out) else {}
        missing += len(ids) - len(got)
        res.update(got)
    with open(os.path.join(d, "sample", "screen", f"{name}.jsonl"), "w") as f:
        for k, v in res.items():
            f.write(json.dumps(v) + "\n")
    print("parsed", len(res), "missing", missing)


if __name__ == "__main__":
    main(*sys.argv[1:5])
