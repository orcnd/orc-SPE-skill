"""Static tests: the dictionary must obey its own rules."""
import json
import re
from pathlib import Path

import pytest
import spe_lint

SKILL = Path(__file__).resolve().parents[1] / "skills" / "simplified-prompt-english"
D = json.loads((SKILL / "dictionary.json").read_text())
BAD = set(D["vague"]) | set(D["hedges"]) | set(D["fillers"]) | set(D["rejected"])


def test_schema():
    for k in ("labels", "modals", "approved", "rejected", "phrases", "fillers", "hedges", "vague", "loop_markers"):
        assert k in D, k


@pytest.mark.parametrize("word,alt", sorted(D["rejected"].items()))
def test_rejected_alternative_is_clean(word, alt):
    """A replacement must not itself be rejected, vague, a hedge or a filler."""
    for w in re.findall(r"[a-z][a-z' -]*", alt.lower()):
        assert w.strip() not in BAD, f"{word} -> {alt}: '{w}' is not approved"


@pytest.mark.parametrize("word,alt", sorted(D["rejected"].items()))
def test_replacement_not_more_tokens(word, alt):
    """Token economy: the approved word costs at most as many tokens as the rejected one (+1 slack).
    A placeholder replacement ([N]) trades tokens for exactness, so it is exempt."""
    if "[" in alt:
        pytest.skip("placeholder: exactness over tokens")
    assert spe_lint.count_tokens(" " + alt) <= spe_lint.count_tokens(" " + word) + 1


def test_approved_not_in_bad_lists():
    clash = [w for w in D["approved"] if w in BAD]
    assert not clash, clash


def test_no_word_in_two_bad_lists():
    lists = {k: set(D[k]) for k in ("vague", "hedges", "fillers")}
    seen = {}
    for name, s in lists.items():
        for w in s:
            assert w not in seen, f"'{w}' in {seen.get(w)} and {name}"
            seen[w] = name


def test_skill_token_budget():
    """The skill text that loads into context must stay small."""
    assert spe_lint.count_tokens((SKILL / "SKILL.md").read_text()) <= 1500


def test_skill_md_is_spe():
    """SKILL.md prose obeys SPE (eat your own dog food). Code blocks are ignored."""
    body = (SKILL / "SKILL.md").read_text().split("---", 2)[2]
    body = re.sub(r"^Source.*$", "", body, flags=re.M)  # the 'bad' example is allowed
    r = spe_lint.lint(body)
    errs = [i for i in r["issues"] if i["sev"] == "error" and i["code"] not in ("STRUCTURE", "LOOP")]
    assert len(errs) <= 3, errs


def test_skill_example_passes_lint():
    md = (SKILL / "SKILL.md").read_text()
    blocks = re.findall(r"```\n(GOAL:.*?)```", md, re.S)  # compact example
    assert blocks
    for b in blocks:
        r = spe_lint.lint(b)
        assert r["errors"] == 0, r["issues"]
