from spectrace.corpus import changes, diff_words, join, passages
from spectrace.parse import units_from_lines
from spectrace.search import lines_covering


def line(text, bold=False, size=10.0, left=0.15):
    return 1, [left, 0.1, 0.8, 0.12], text, bold, size


SAMPLE = [
    line("AC-7 UNSUCCESSFUL LOGON ATTEMPTS", bold=True, size=11),
    line("Control:"),
    line("a. Enforce a limit of consecutive invalid logon attempts; and"),
    line("b. Automatically lock the account."),
    line("Discussion: Applies to local and network logons."),
    line("Related Controls: AC-2."),
    line("(1) UNSUCCESSFUL LOGON ATTEMPTS | AUTOMATIC ACCOUNT LOCK", bold=True),
    line("[Withdrawn: Incorporated into AC-7.]"),
]


def test_controls_and_enhancements_are_separated():
    control, enhancement = units_from_lines(SAMPLE, "r5")
    assert control.id == "AC-7" and not control.withdrawn
    assert enhancement.id == "AC-7(1)" and enhancement.withdrawn


def test_passages_skip_withdrawn_and_cross_references():
    units = [u.as_dict() for u in units_from_lines(SAMPLE, "r5")]
    found = passages(units)
    assert [p["part"] for p in found] == ["statement", "guidance"]
    assert "Related" not in found[1]["text"]


def test_ledger_marks_new_and_withdrawn_controls():
    r5 = [u.as_dict() for u in units_from_lines(SAMPLE, "r5")]
    r4 = [dict(r5[1], rev="r4", withdrawn=False)]
    status = {row["id"]: row["status"] for row in changes(r4 + r5)}
    assert status == {"AC-7": "new", "AC-7(1)": "withdrawn"}


def test_word_diff():
    ops = diff_words("lock the account", "lock the user account")
    assert ["insert", "", "user"] in ops


def test_sentence_maps_back_to_its_lines():
    lines = [
        {"text": "Enforce a limit. Lock the"},
        {"text": "account for a period."},
        {"text": "Then review."},
    ]
    assert lines_covering(lines, "Lock the account for a period.") == [0, 1]
    assert join([{"text": "multi-"}, {"text": "factor"}]) == "multi-factor"
