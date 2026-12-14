#!/usr/bin/env python3
"""SPE benchmark.

For each case: a rewriter model rewrites the verbose prompt with the skill,
runs the linter, fixes lint errors (fix passes), then a judge model scores
fidelity, invented constraints and ambiguity.

Usage: python run_bench.py --tag loop1-it0 [--split all|train|holdout] [--only c01,c02]
"""
import argparse
import concurrent.futures as cf
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "simplified-prompt-english"
sys.path.insert(0, str(SKILL))
import spe_lint  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"
RESULTS.mkdir(exist_ok=True)

WEIGHTS = {"fidelity": 0.30, "behavior": 0.15, "compression": 0.20, "lint": 0.15, "clarity": 0.20}
TEST_VERSION = 4
PROBES = json.loads((Path(__file__).resolve().parent / "probes.json").read_text())
INVENTED_PENALTY = 0.05


def claude(system: str, user: str, model: str, timeout=240) -> str:
    for attempt in range(3):
        try:
            p = subprocess.run(
                ["claude", "-p", "--model", model, "--system-prompt", system, "--tools", "", "--strict-mcp-config"],
                input=user, capture_output=True, text=True, timeout=timeout, cwd="/tmp",
            )
            if p.returncode == 0 and p.stdout.strip():
                return p.stdout.strip()
        except subprocess.TimeoutExpired:
            pass
        time.sleep(2 * (attempt + 1))
    raise RuntimeError("claude call failed")


SKILL_MODE = "md_only"  # "md+table" = Loop 1-3


def skill_system() -> str:
    if SKILL_MODE == "md_only":
        return (SKILL / "SKILL.md").read_text()
    d = json.loads((SKILL / "dictionary.json").read_text())
    table = "\n".join(f"{k} -> {v or '(delete)'}" for k, v in {**d["phrases"], **d["rejected"]}.items())
    return (
        (SKILL / "SKILL.md").read_text()
        + "\n\n## Replacement table\n" + table
        + "\n\n## Words to avoid\nVague: " + ", ".join(d["vague"])
        + "\nHedges: " + ", ".join(d["hedges"]) + "\nFillers: " + ", ".join(d["fillers"])
    )


def strip_fence(t: str) -> str:
    t = re.sub(r"^\s*<(prompt|source|rewrite)>\s*|\s*</(prompt|source|rewrite)>\s*$", "", t.strip())
    m = re.match(r"^```[\w-]*\n(.*)\n```\s*$", t.strip(), re.S)
    return m.group(1) if m else t.strip()


REWRITE_TASK = "Rewrite the prompt in <source> in SPE. Output only the rewritten prompt. No preamble.\n<source>\n{src}\n</source>"
FIX_TASK = (
    "The linter found errors in your SPE prompt. Fix each error. Keep every fact and constraint. "
    "Output only the fixed prompt.\n<prompt>\n{p}\n</prompt>\n<lint>\n{issues}\n</lint>"
)

JUDGE_SYS = "You are a strict evaluator of prompt rewrites. Output JSON only."
JUDGE_VERSION = 2
JUDGE_TASK = """SOURCE is an original prompt. REWRITE is a shorter version of it.
MUST is a list of requirements from SOURCE.

Do these 3 tasks:
1. For each MUST item, give a verdict: "kept" (REWRITE states it with the same meaning), "partial" (weaker, or meaning changed), or "missing".
2. List each constraint in REWRITE that SOURCE does not state or imply, and that changes the behavior ("invented"). Do not list format labels or obvious paraphrases.
3. List each instruction in REWRITE that a model can read in 2 different ways AND that is clearer in SOURCE ("ambiguous"). Quote it. Do not list an ambiguity that SOURCE has too: list it in "inherited".
A marker like [?name] is an explicit gap for the author: it is not invented and not ambiguous.

Output JSON only:
{{"must":[{{"item":"...","verdict":"kept|partial|missing"}}],"invented":["..."],"ambiguous":["..."],"inherited":["..."]}}

<SOURCE>
{src}
</SOURCE>
<REWRITE>
{rw}
</REWRITE>
<MUST>
{must}
</MUST>"""


def parse_json(t: str) -> dict:
    t = strip_fence(t)
    m = re.search(r"\{.*\}", t, re.S)
    return json.loads(m.group(0))


def check_probe(out: str, c: dict) -> bool:
    out = strip_fence(out).strip()
    t = c["type"]
    if t == "equals":
        return out.strip().strip(".").strip() == c["value"]
    if t == "regex":
        return re.search(c["value"], out) is not None
    if t == "not_regex":
        return re.search(c["value"], out) is None
    if t == "max_sentences":
        return len([x for x in re.split(r"(?<=[.!?])\s+", out) if x.strip()]) <= c["value"]
    if t == "all":
        return all(check_probe(out, x) for x in c["items"])
    try:
        j = parse_json(out)
    except Exception:
        return False
    if t == "json_null_any":
        return any(v is None for v in j.values())
    if t == "json":
        if len(j) != c["keys"]:
            return False
        return all(str(j.get(k, "")).lower() == str(v).lower() for k, v in c["expect"].items())
    return False


def behavior(prompt: str, cid: str, model: str):
    probes = PROBES.get(cid)
    if not probes:
        return None
    ok = [check_probe(claude(prompt, p["input"], model), p["check"]) for p in probes]
    return sum(ok) / len(ok)


def run_case(case, rewriter, judge, fix_passes, system):
    src = case["prompt"]
    rw = strip_fence(claude(system, REWRITE_TASK.format(src=src), rewriter))
    lint = spe_lint.lint(rw, source=src)
    passes = 0
    while lint["errors"] and passes < fix_passes:
        issues = "\n".join(f"{i['code']}: {i['msg']}" for i in lint["issues"] if i["sev"] == "error" or i["code"] == "REPEAT")
        rw2 = strip_fence(claude(system, FIX_TASK.format(p=rw, issues=issues), rewriter))
        lint2 = spe_lint.lint(rw2, source=src)
        passes += 1
        if lint2["errors"] <= lint["errors"]:
            rw, lint = rw2, lint2
    budget_errs = sum(1 for i in lint["issues"] if i["code"] == "BUDGET")
    lint_score = max(0.0, 1.0 - (lint["errors"] - budget_errs) / max(1, lint["sentences"]))
    j = None
    for _ in range(2):
        try:
            j = parse_json(claude(JUDGE_SYS, JUDGE_TASK.format(src=src, rw=rw, must="\n".join(f"- {m}" for m in case["must"])), judge))
            break
        except Exception:
            continue
    if j is None:
        j = {"must": [], "invented": [], "ambiguous": ["JUDGE_FAILED"]}
    val = {"kept": 1.0, "partial": 0.5, "missing": 0.0}
    verdicts = [val.get(x.get("verdict", "missing"), 0.0) for x in j.get("must", [])]
    fidelity = sum(verdicts) / max(1, len(case["must"]))
    t_src, t_rw = spe_lint.count_tokens(src), lint["tokens"]
    ratio = t_rw / t_src
    compression = max(0.0, min(1.0, (1 - ratio) / 0.5))  # 50% shorter = 1.0
    clarity = max(0.0, 1 - 0.25 * len(j.get("ambiguous", [])))
    invented = len(j.get("invented", []))
    beh = behavior(rw, case["id"], rewriter)
    parts = {"fidelity": fidelity, "compression": compression, "lint": lint_score, "clarity": clarity}
    if beh is not None:
        parts["behavior"] = beh
    wsum = sum(WEIGHTS[k] for k in parts)
    total = sum(WEIGHTS[k] * v for k, v in parts.items()) / wsum
    total = max(0.0, total - INVENTED_PENALTY * invented)
    return {
        "id": case["id"], "cat": case["cat"], "split": case["split"],
        "tokens_src": t_src, "tokens_rw": t_rw, "ratio": round(ratio, 3),
        "fidelity": round(fidelity, 3), "compression": round(compression, 3), "lint": round(lint_score, 3),
        "lint_errors": lint["errors"], "clarity": round(clarity, 3), "invented": invented, "fix_passes": passes,
        "inherited": len(j.get("inherited", [])), "behavior": beh, "score": round(total, 4), "rewrite": rw, "judge": j,
        "lint_issues": [f"{i['code']}: {i['msg']}" for i in lint["issues"]],
    }


def run_case_rep(case, rewriter, judge, fix_passes, system, reps):
    runs = [run_case(case, rewriter, judge, fix_passes, system) for _ in range(reps)]
    r = dict(runs[0])
    for k in ("tokens_rw", "ratio", "fidelity", "compression", "lint", "clarity", "invented", "score"):
        r[k] = round(sum(x[k] for x in runs) / reps, 4)
    bs = [x["behavior"] for x in runs if x["behavior"] is not None]
    r["behavior"] = round(sum(bs) / len(bs), 4) if bs else None
    r["score_runs"] = [x["score"] for x in runs]
    r["alt_rewrites"] = [x["rewrite"] for x in runs[1:]]
    return r


def aggregate(rows):
    def avg(rs, k):
        return round(sum(r[k] for r in rs) / max(1, len(rs)), 4)
    out = {}
    for name, rs in (("all", rows), ("train", [r for r in rows if r["split"] == "train"]),
                     ("holdout", [r for r in rows if r["split"] == "holdout"]),
                     ("loop", [r for r in rows if r["cat"] == "loop"])):
        if rs:
            out[name] = {k: avg(rs, k) for k in ("score", "fidelity", "compression", "lint", "clarity", "ratio", "invented")}
            out[name]["n"] = len(rs)
            bs = [r["behavior"] for r in rs if r.get("behavior") is not None]
            if bs:
                out[name]["behavior"] = round(sum(bs) / len(bs), 4)
            out[name]["token_saving"] = round(1 - sum(r["tokens_rw"] for r in rs) / sum(r["tokens_src"] for r in rs), 4)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--split", default="all")
    ap.add_argument("--only", default="")
    ap.add_argument("--rewriter", default="sonnet")
    ap.add_argument("--judge", default="sonnet")
    ap.add_argument("--fix-passes", type=int, default=2)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--repeats", type=int, default=2)
    a = ap.parse_args()
    cases = [json.loads(l) for l in (Path(__file__).parent / "cases.jsonl").read_text().splitlines() if l.strip()]
    if a.split != "all":
        cases = [c for c in cases if c["split"] == a.split]
    if a.only:
        ids = set(a.only.split(","))
        cases = [c for c in cases if c["id"] in ids]
    system = skill_system()
    t0 = time.time()
    rows = []
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(run_case_rep, c, a.rewriter, a.judge, a.fix_passes, system, a.repeats): c for c in cases}
        for f in cf.as_completed(futs):
            try:
                rows.append(f.result())
            except Exception as e:
                print("FAIL", futs[f]["id"], e, file=sys.stderr)
    rows.sort(key=lambda r: r["id"])
    agg = aggregate(rows)
    out = {"tag": a.tag, "test_version": TEST_VERSION, "time_s": round(time.time() - t0, 1), "skill_tokens": spe_lint.count_tokens(system),
           "config": vars(a), "aggregate": agg, "cases": rows}
    (RESULTS / f"{a.tag}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"{'id':5} {'score':>6} {'fid':>5} {'cmp':>5} {'lint':>5} {'clar':>5} {'inv':>3} {'ratio':>5}")
    for r in rows:
        print(f"{r['id']:5} {r['score']:6.3f} {r['fidelity']:5.2f} {r['compression']:5.2f} {r['lint']:5.2f} {r['clarity']:5.2f} {r['invented']:4.1f} {r['ratio']:5.2f}")
    for k, v in agg.items():
        print(k.upper(), json.dumps(v))
    print(f"time={out['time_s']}s skill_tokens={out['skill_tokens']}")


if __name__ == "__main__":
    main()
