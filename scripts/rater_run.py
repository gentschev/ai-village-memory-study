"""Reference raters for the validation set (SAMPLE_PLAN_v4, "Validation", step 2). Added 2026-11-29.
Runs a non-Claude rater over validation/rater/ in batches: `codex` (GPT, Codex CLI, read-only sandbox) or `agy`
(Gemini 4 Neon). The rater works inside the rater directory only (instructions, packets, old and new memory
files), reads no labels, and returns one JSON object per item as its final message. The Claude Opus rater runs
as Claude Code subagents with the same instructions (brief in validation/opus_brief.txt).
Usage: python -I scripts/rater_run.py data/derived/rewrites <codex|agy> [batch_size] [missing]
Env VSET picks the item set (default validation; validation/reserve for the reader v4 re-check).
"missing" labels only items absent from <runner>.jsonl and keeps the rest (see missing()).
Writes validation/raters/<runner>/batch_##.{ids,out} and validation/raters/<runner>.jsonl. Reruns skip complete
batches."""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

PAR = 3
VSET = os.environ.get("VSET", "validation")  # item set; VSET=validation/reserve for the v4 re-check (11-29)


def prompt(ids):
    return ("You are a reference rater in a study of how AI agents rewrite their memory files. Work only inside the "
            "current directory; do not read, list or search anything outside it, and do not use the web or edit files.\n"
            "1. Read READER_PROMPT_v3.md in full: it is your instructions.\n"
            f"2. Your items: {', '.join(ids)}. For each item read packets/<id>.txt. Search newmem/<id>.txt (and "
            "oldmem/<id>.txt when the instructions call for the old memory) with grep before choosing G1, and whenever "
            "the candidates do not settle the item.\n"
            "3. Judge each item independently. For shell work use only grep, sed, cat, head, tail, wc, ls, rg, find, "
            "awk, nl, sort, uniq, cut, diff, tr and echo; no python or other interpreters.\n"
            "4. Your final message must be only the JSON objects, one per line, one per item, keys exactly as in the "
            "Output section of the instructions, in item order. Nothing else.")


def parse(txt, ids):
    got = {}
    for l in txt.splitlines():
        l = l.strip().strip(",")
        if l.startswith("{"):
            try:
                o = json.loads(l)
            except json.JSONDecodeError:
                continue
            if o.get("item_id") in ids:
                got[o["item_id"]] = o
    return got


def run(runner, rd, ids, out):
    p = prompt(ids)
    if runner == "codex":
        subprocess.run(["codex", "exec", "-s", "read-only", "--ephemeral", "--skip-git-repo-check", "-m", "gpt-6.2-sol",
                        "-c", 'model_reasoning_effort="medium"', "-C", rd, "-o", out, "-"],
                       input=p, text=True, capture_output=True, timeout=5400)
    else:
        allow = [f"command({c})" for c in ("grep", "cat", "sed", "head", "tail", "wc", "ls", "rg", "find", "awk", "nl", "sort", "uniq", "cut", "diff", "tr",
                                                  "echo", "printf", "true")] + [f"read_file({rd})"]
        r = subprocess.run(["agy", "-p", p, "--model", "gemini-4-neon", "--effort", "medium", "--mode", "plan", "--sandbox",
                            "--settings", json.dumps({"permissions": {"allow": allow}})],
                           text=True, capture_output=True, stdin=subprocess.DEVNULL, cwd=rd, timeout=5400)
        open(out, "w").write(r.stdout)
        open(out.replace(".out", ".err"), "w").write(r.stderr[-5000:])


def missing(d, runner, rd, ids, bs):
    """Label only the items absent from <runner>.jsonl, in batches of bs, retrying each batch up to 3 times, and
    add them to the file (existing labels are kept). Added 11-29 after Gemini runs failed on denied commands."""
    od = os.path.join(d, VSET, "raters", runner)
    path = os.path.join(d, VSET, "raters", f"{runner}.jsonl")
    os.makedirs(od, exist_ok=True)
    have = load_jsonl(path)
    todo = [i for i in ids if i not in have]
    print(runner, "missing", len(todo), todo, flush=True)
    for b in range(0, len(todo), bs):
        part = todo[b:b + bs]
        for t in range(3):
            left = [i for i in part if i not in have]
            if not left:
                break
            out = os.path.abspath(os.path.join(od, f"missing_{left[0]}_{t}.out"))
            run(runner, rd, left, out)
            have.update(parse(open(out).read(), set(left)) if os.path.exists(out) else {})
    with open(path, "w") as f:
        for i in ids:
            if i in have:
                f.write(json.dumps(have[i]) + "\n")
    print("now", len(have), "of", len(ids), "still missing", [i for i in ids if i not in have])


def load_jsonl(path):
    return {o["item_id"]: o for o in map(json.loads, open(path))} if os.path.exists(path) else {}


def main(d, runner, bs="20", mode=""):
    bs = int(bs)
    if mode == "missing":
        rd = os.path.abspath(os.path.join(d, VSET, "rater"))
        return missing(d, runner, rd, open(os.path.join(rd, "ids.txt")).read().split(), bs)
    rd = os.path.abspath(os.path.join(d, VSET, "rater"))
    ids = open(os.path.join(rd, "ids.txt")).read().split()
    od = os.path.join(d, VSET, "raters", runner)
    os.makedirs(od, exist_ok=True)
    jobs = []
    for b in range(0, len(ids), bs):
        part = ids[b:b + bs]
        out = os.path.abspath(os.path.join(od, f"batch_{b // bs:02d}.out"))
        if os.path.exists(out) and len(parse(open(out).read(), set(part))) == len(part):
            continue
        jobs.append((part, out))
    print(runner, len(ids), "items,", len(jobs), "batches to run", flush=True)
    with ThreadPoolExecutor(PAR) as ex:
        list(ex.map(lambda j: run(runner, rd, *j), jobs))
    res = {}
    for b in range(0, len(ids), bs):
        out = os.path.join(od, f"batch_{b // bs:02d}.out")
        if os.path.exists(out):
            res.update(parse(open(out).read(), set(ids[b:b + bs])))
    with open(os.path.join(d, VSET, "raters", f"{runner}.jsonl"), "w") as f:
        for i in ids:
            if i in res:
                f.write(json.dumps(res[i]) + "\n")
    print("parsed", len(res), "of", len(ids), "missing", [i for i in ids if i not in res][:20])


if __name__ == "__main__":
    main(*sys.argv[1:5])
