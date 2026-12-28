"""Checks the scoring with a pretend detector, so we know the right numbers in advance."""

from eval import score as score_file


def value(pii_type, text, start):
    return {"type": pii_type, "value": text, "start": start, "end": start + len(text)}


PHONE = value("PHONE", "98765 43210", 0)
NOTHING = {"values": 0, "correct": 0, "hidden": 0, "matches": 0}


def score_one(monkeypatch, answers, matches):
    # monkeypatch swaps the real detector for a pretend one during this test only.
    monkeypatch.setattr(score_file, "find_pii", lambda text: matches)
    return score_file.score([{"text": "", "answers": answers}])


def test_correct_match(monkeypatch):
    counts = score_one(monkeypatch, [PHONE], [PHONE])
    assert counts["PHONE"] == {"values": 1, "correct": 1, "hidden": 1, "matches": 1}
    assert counts["PAN"] == NOTHING


def test_missed_value(monkeypatch):
    counts = score_one(monkeypatch, [PHONE], [])
    assert counts["PHONE"] == {"values": 1, "correct": 0, "hidden": 0, "matches": 0}


def test_false_match(monkeypatch):
    counts = score_one(monkeypatch, [], [PHONE])
    assert counts["PHONE"] == {"values": 0, "correct": 0, "hidden": 0, "matches": 1}


def test_wrong_label_is_not_correct_but_nothing_leaks(monkeypatch):
    counts = score_one(monkeypatch, [PHONE], [value("ACCOUNT", "98765 43210", 0)])
    assert counts["PHONE"] == {"values": 1, "correct": 0, "hidden": 1, "matches": 0}
    assert counts["ACCOUNT"]["matches"] == 1


def test_one_visible_digit_is_a_leak(monkeypatch):
    counts = score_one(monkeypatch, [PHONE], [value("PHONE", "98765 4321", 0)])
    assert counts["PHONE"] == {"values": 1, "correct": 0, "hidden": 0, "matches": 1}


def test_two_matches_can_hide_one_value(monkeypatch):
    halves = [value("PHONE", "98765", 0), value("PHONE", "43210", 6)]
    assert score_one(monkeypatch, [PHONE], halves)["PHONE"]["hidden"] == 1


def test_percent():
    assert score_file.percent(1, 3) == "33.3%"
    assert score_file.percent(0, 0) == "-"


def problems_of(monkeypatch, answers, matches):
    monkeypatch.setattr(score_file, "find_pii", lambda text: matches)
    return score_file.find_problems([{"id": "m-1", "text": "", "answers": answers}])


def test_problems(monkeypatch):
    account = value("ACCOUNT", "98765 43210", 0)
    assert problems_of(monkeypatch, [PHONE], [PHONE]) == []
    assert problems_of(monkeypatch, [PHONE], []) == [("m-1", "LEAK", "PHONE", "98765 43210")]
    assert problems_of(monkeypatch, [PHONE], [account]) == [
        ("m-1", "wrong label", "PHONE", "98765 43210"),
        ("m-1", "false match", "ACCOUNT", "98765 43210"),
    ]


def test_groups():
    # Sizes only. This doesn't score the exam.
    groups = score_file.group_messages("eval/messages_test.jsonl")
    assert {title: len(group) for title, group in groups.items()} == {
        "Hinglish and Hindi": 300,
        "English": 60,
        "Only Hinglish": 265,
        "Only Hindi": 35,
        "Written by the AI": 290,
        "Written by the owner": 70,
    }
