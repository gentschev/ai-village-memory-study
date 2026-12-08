"""Run a non-Claude reader over prompt files for the correction study (added 2026-12-06).

Each input file is a full prompt (instructions plus material). Output goes to <out_dir>/<same name>.out.
Runners: agy (Gemini 4 Neon, plan mode, sandbox, no tool permissions) or codex (GPT-6.2 Sol, read-only sandbox).
Files whose output already exists and is non-empty are skipped. Four run at a time.
Usage: python -I scripts/corrections_run.py <agy|codex> <out_dir> <prompt files ...>
"""
import concurrent.futures as cf, json, os, subprocess, sys

runner, out_dir, files = sys.argv[1], sys.argv[2], sys.argv[3:]
os.makedirs(out_dir, exist_ok=True)


def run(path):
    path = os.path.abspath(path)
    out = os.path.join(os.path.abspath(out_dir), os.path.basename(path) + ".out")
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return path, "skipped"
    prompt = open(path).read()
    if runner == "codex":
        cmd = ["codex", "exec", "-s", "read-only", "--ephemeral", "--skip-git-repo-check", "-m", "gpt-6.2-sol",
               "-c", 'model_reasoning_effort="medium"', "-o", out, "-"]
        r = subprocess.run(cmd, input=prompt, text=True, capture_output=True, cwd=os.path.dirname(out), timeout=3600)
    else:
        cmd = ["agy", "-p", prompt, "--model", "gemini-4-neon", "--effort", "medium", "--mode", "plan", "--sandbox",
               "--settings", json.dumps({"permissions": {"allow": []}})]
        r = subprocess.run(cmd, text=True, capture_output=True, stdin=subprocess.DEVNULL, cwd=os.path.dirname(out),
                           timeout=3600)
        open(out, "w").write(r.stdout)
    return path, f"exit {r.returncode}, {os.path.getsize(out) if os.path.exists(out) else 0} bytes"


with cf.ThreadPoolExecutor(4) as ex:
    for path, status in ex.map(run, files):
        print(os.path.basename(path), status, flush=True)
