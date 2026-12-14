"""Unit tests: the linter finds known violations and passes clean SPE."""
import spe_lint

CLEAN = """GOAL: Classify each support ticket.
INPUT: One ticket text.
RULES:
- NEVER give more than 1 category.
- IF 2 categories fit, select the category with more urgency for the customer.
OUTPUT: Exactly one of: Billing, Bug, Feature Request, Account Access, Other.
"""

LOOP_CLEAN = """GOAL: Make the function faster.
METRIC: Median time of 5 benchmark runs.
STATE: A list of each idea and its result.
STEPS:
1. Select 1 idea that is not in STATE.
2. Change the code.
3. Run the tests and the benchmark.
4. IF the tests pass and the time decreases, keep the change. ELSE revert it.
5. Record the idea and the result in STATE.
STOP: 8 iterations OR time at most 50% of the baseline.
OUTPUT: The fastest code and STATE.
"""


def codes(text):
    return [i["code"] for i in spe_lint.lint(text)["issues"] if i["sev"] == "error"]


def test_clean_passes():
    assert spe_lint.lint(CLEAN)["errors"] == 0, spe_lint.lint(CLEAN)["issues"]


def test_loop_clean_passes():
    r = spe_lint.lint(LOOP_CLEAN)
    assert r["loop"] and r["errors"] == 0, r["issues"]


def test_filler():
    assert "FILLER" in codes("Please write the summary.")


def test_hedge():
    assert "HEDGE" in codes("Try to keep the answer under 100 words.")


def test_vague():
    assert "VAGUE" in codes("Give a short answer with some examples.")


def test_rejected():
    assert "REJECTED" in codes("Utilize the API to retrieve the data.")


def test_phrase():
    assert "PHRASE" in codes("In order to help, read the file.")


def test_length():
    s = "Write " + " ".join(["word"] * 30) + "."
    assert "LENGTH" in codes(s)


def test_one_action():
    assert "ONE_ACTION" in codes("Read the file and write a summary.")


def test_loop_missing_sections():
    r = spe_lint.lint("Iterate on the draft until it is done. Output the draft.")
    assert [i["sev"] for i in r["issues"] if i["code"] == "LOOP"].count("error") == 1  # STOP required
    assert [i["sev"] for i in r["issues"] if i["code"] == "LOOP"].count("warn") == 2   # METRIC, STATE advised


def test_compact_chain_is_split():
    r = spe_lint.lint("GOAL: x\nSTEPS (repeat): select item → write tests → run until pass → add to STATE\nSTOP: 3 iterations")
    assert r["sentences"] == 6 and "STEPS" in r["labels"]


def test_structure_required_for_long():
    long = " ".join(["Write the answer in English."] * 15)
    assert "STRUCTURE" in codes(long)


def test_code_ignored():
    assert spe_lint.lint('GOAL: Print it.\nOUTPUT: `please utilize some things`')["errors"] == 0


def test_passive_is_warning():
    r = spe_lint.lint("The file is processed by the tool.")
    assert any(i["code"] == "PASSIVE" and i["sev"] == "warn" for i in r["issues"])


def test_repeat_detected():
    t = "GOAL: summarize meeting transcript\nINPUT: meeting transcript\nRULES:\n- include action items with owner\nCHECK: each action item has owner"
    r = spe_lint.lint(t)
    assert [i["code"] for i in r["issues"]].count("REPEAT") >= 2


def test_no_false_repeat():
    assert "REPEAT" not in [i["code"] for i in spe_lint.lint(LOOP_CLEAN)["issues"]]
