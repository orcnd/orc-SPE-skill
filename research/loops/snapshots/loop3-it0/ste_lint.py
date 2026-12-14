#!/usr/bin/env python3
"""STE-P linter: checks a prompt against the STE-P rules.

Usage: python ste_lint.py FILE [--source ORIGINAL] [--json]
       cat prompt.txt | python ste_lint.py - [--json]
Exit code 0 = no errors, 1 = errors.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DICT = json.loads((HERE / "dictionary.json").read_text())

MAX_WORDS_INSTRUCTION = 20
MAX_WORDS_DESCRIPTION = 25
LABEL_RE = re.compile(r"^\s*(#+\s*)?([A-Z]{3,})(\s*\([^)]*\))?\s*:?", re.M)

try:
    import tiktoken

    _ENC = tiktoken.get_encoding("o200k_base")

    def count_tokens(text: str) -> int:
        return len(_ENC.encode(text))
except Exception:  # pragma: no cover

    def count_tokens(text: str) -> int:
        return max(1, round(len(text) / 4))


def _word_re(term: str) -> re.Pattern:
    t = re.escape(term)
    return re.compile(rf"(?<![\w-]){t}(?![\w-])", re.I)


_REJECTED = [(k, v, _word_re(k)) for k, v in DICT["rejected"].items()]
_PHRASES = [(k, v, _word_re(k)) for k, v in DICT["phrases"].items()]
_FILLERS = [(w, _word_re(w)) for w in DICT["fillers"]]
_HEDGES = [(w, _word_re(w)) for w in DICT["hedges"]]
_VAGUE = [(w, _word_re(w)) for w in DICT["vague"]]
_VERBS = set(DICT["verbs_for_split_check"])
_LABELS = set(DICT["labels"].keys())
_LOOP = [_word_re(w) if not w.endswith("-") else re.compile(re.escape(w), re.I) for w in DICT["loop_markers"]]
_PASSIVE = re.compile(r"\b(is|are|was|were|be|been|being)\s+(\w+ed|given|made|written|done|taken|shown|kept|sent|run)\b", re.I)
_CODE = re.compile(r"```.*?```|`[^`]*`|\{[^{}]*\}|\[[^\[\]]*\]|\"[^\"]*\"", re.S)


def strip_code(text: str) -> str:
    """Remove code, JSON skeletons, placeholders and quoted literals: they are data, not prose."""
    return _CODE.sub(" ", text)


def sentences(text: str):
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        line = re.sub(r"^([-*•]|\d+[.)])\s+", "", line)
        line = re.sub(r"^[A-Z]{3,}(\s*\([^)]*\))?\s*:\s*", "", line)
        for s in re.split(r"(?<=[.!?;])\s+|\s+(?:>|→|->)\s+", line):
            s = s.strip()
            if s:
                out.append(s)
    return out


def words(s: str):
    return re.findall(r"[A-Za-z0-9][\w'/-]*", s)


_STOP = set("a an the of to in on for and or with by from at as is are be each all any only one no not if else it its this that your you".split())


def _content(line: str) -> set:
    return {w.lower().rstrip("s") for w in words(line) if w.lower() not in _STOP and len(w) > 2}


def repeats(text: str):
    """Pairs of lines that say the same thing (content-word overlap)."""
    lines = []
    for raw in strip_code(text).splitlines():
        body = re.sub(r"^\s*([-*•]|\d+[.)])?\s*([A-Z]{3,}(\s*\([^)]*\))?\s*:)?\s*", "", raw).strip()
        c = _content(body)
        if len(c) >= 2:
            lines.append((raw.strip(), c))
    out = []
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            a, b = lines[i][1], lines[j][1]
            if len(a & b) / min(len(a), len(b)) >= 0.67:
                out.append((lines[i][0], lines[j][0]))
    return out


def is_loop_prompt(text: str) -> bool:
    if re.search(r"^\s*(METRIC|STOP|STATE)\s*:", text, re.M):
        return True
    return any(p.search(text) for p in _LOOP)


def lint(text: str, source: str | None = None, budget: float = 0.7) -> dict:
    prose = strip_code(text)
    issues = []

    def add(code, msg, sev="error"):
        issues.append({"code": code, "sev": sev, "msg": msg})

    for k, v, rx in _PHRASES:
        for _ in rx.finditer(prose):
            add("PHRASE", f"'{k}' -> '{v or '(delete)'}'")
    for k, v, rx in _REJECTED:
        for _ in rx.finditer(prose):
            add("REJECTED", f"'{k}' -> '{v}'")
    for w, rx in _FILLERS:
        for _ in rx.finditer(prose):
            add("FILLER", f"delete '{w}'")
    for w, rx in _HEDGES:
        for _ in rx.finditer(prose):
            add("HEDGE", f"'{w}': state the rule or the condition")
    for w, rx in _VAGUE:
        for _ in rx.finditer(prose):
            add("VAGUE", f"'{w}': give a number, a list or a test")

    sents = sentences(prose)
    for s in sents:
        n = len(words(s))
        if n > MAX_WORDS_DESCRIPTION:
            add("LENGTH", f"{n} words (max {MAX_WORDS_DESCRIPTION}): '{s[:60]}...'")
        # two actions joined by 'and' in one sentence
        m = re.search(r"\b(and|then)\s+(\w+)", s, re.I)
        if m and m.group(2).lower() in _VERBS:
            first = words(s)[0].lower() if words(s) else ""
            if first in _VERBS:
                add("ONE_ACTION", f"split into 2 steps: '{s[:60]}'")
    for a, b in repeats(text):
        add("REPEAT", f"'{b[:50]}' repeats '{a[:50]}': delete one or merge", "warn")
    for m in _PASSIVE.finditer(prose):
        add("PASSIVE", f"'{m.group(0)}': use active voice", "warn")

    tokens = count_tokens(text)
    labels = {m.group(2) for m in LABEL_RE.finditer(text)} & _LABELS
    loop = is_loop_prompt(text)
    if tokens > 60:
        if "GOAL" not in labels:
            add("STRUCTURE", "missing GOAL: section")
        if "OUTPUT" not in labels and not loop:
            add("STRUCTURE", "no OUTPUT: section (OK only IF the source gives no format)", "warn")
    loop = is_loop_prompt(text)
    if loop:
        if "STOP" not in labels:
            add("LOOP", "loop prompt missing STOP: section")
        for req in ("METRIC", "STATE"):
            if req not in labels:
                add("LOOP", f"loop prompt has no {req}: (OK only IF a harness runs the loop)", "warn")

    if source is not None:
        limit = int(count_tokens(source) * budget)
        if tokens > limit:
            add("BUDGET", f"{tokens} tokens, limit {limit} ({int(budget*100)}% of source). Remove repeats and obvious steps.")
    errors = [i for i in issues if i["sev"] == "error"]
    n_sent = max(1, len(sents))
    score = max(0.0, 1.0 - len(errors) / n_sent)
    return {
        "tokens": tokens,
        "sentences": len(sents),
        "labels": sorted(labels),
        "loop": loop,
        "errors": len(errors),
        "warnings": len(issues) - len(errors),
        "score": round(score, 3),
        "issues": issues,
    }


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    text = sys.stdin.read() if argv[1] == "-" else Path(argv[1]).read_text()
    src = None
    if "--source" in argv:
        src = Path(argv[argv.index("--source") + 1]).read_text()
    r = lint(text, source=src)
    if "--json" in argv:
        print(json.dumps(r, indent=2))
    else:
        for i in r["issues"]:
            print(f"{i['sev'].upper():5} {i['code']:10} {i['msg']}")
        print(f"tokens={r['tokens']} sentences={r['sentences']} errors={r['errors']} score={r['score']}")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
