import pytest

from sellercheck.agent import guard, investigate, suggestion
from sellercheck.fetch import is_page
from sellercheck.rules import Snapshot, check_list, check_publisher, parse

P = "ads.example"


def snap(files, sellers=None):
    """files: {domain: text, or None if the file could not be read}"""
    sellers = sellers or [("100", "Pub", "pub.com", "PUBLISHER"), ("200", "Other", "other.com", "PUBLISHER"), ("300", "Exchange", "ex.com", "INTERMEDIARY")]
    return Snapshot({"platform": P, "tag": "tag1",
                     "sellers": [dict(zip(("seller_id", "name", "domain", "seller_type"), s)) for s in sellers],
                     "files": [{"domain": d, "file": "ads.txt", "read": t is not None, "lines": parse(t or "", P)} for d, t in files.items()]})


@pytest.mark.parametrize("text, verdict", [
    (f"{P}, 100, DIRECT, tag1", "ok"),
    (f"  {P.upper()} ,100, direct # note", "ok"),
    (f"{P}, 999, DIRECT", "unlisted_id"),
    (f"{P}, 200, DIRECT", "other_account"),
    (f"{P}, 100, RESELLER", "no_direct_line"),
    (f"# {P}, 100, DIRECT", "no_direct_line"),
    ("google.com, pub-1, DIRECT", "no_direct_line"),
    (None, "not_checked"),
])
def test_verdicts(text, verdict):
    s = snap({"pub.com": text})
    assert check_publisher(s, s.sellers[0])["verdict"] == verdict


def test_an_unread_file_is_never_a_finding():
    s = snap({"pub.com": None})
    assert s.lines("pub.com") is None and check_list(s) == []


def test_suggested_line_fixes_the_problem():
    text = f"{P}, 999, DIRECT"
    s = snap({"pub.com": text})
    line = suggestion(s, s.sellers[0], "unlisted_id").split("with: ")[1]
    fixed = snap({"pub.com": text + "\n" + line})
    assert check_publisher(fixed, fixed.sellers[0])["verdict"] == "ok"


def test_list_problems():
    s = snap({"pub.com": f"{P}, 200, RESELLER\n{P}, 999, RESELLER\n{P}, 300, RESELLER"},
             [("100", "A", "pub.com", "PUBLISHER"), ("100", "A", "two.com", "PUBLISHER"), ("200", "Other", "other.com", "PUBLISHER"), ("300", "Ex", "ex.com", "INTERMEDIARY")])
    assert [(f["kind"], f["id"]) for f in check_list(s)] == [("id_not_in_list", "999"), ("id_on_two_domains", "100"), ("publisher_account_resold", "200")]


def script(*calls):
    """A stand-in for the model that makes fixed tool calls."""
    it = iter(calls)
    return lambda messages: {"role": "assistant", "tool_calls": [{"function": {"name": n, "arguments": a}} for n, a in [next(it)]]}


READ, FIND = ("read_lines", {"domain": "pub.com"}), ("find_account", {"id": "999"})


def done(verdict, cited="", note=""):
    return ("submit", {"verdict": verdict, "cited_id": cited, "note": note})


@pytest.mark.parametrize("calls, held", [
    ([READ, FIND, done("unlisted_id", "999", "ID 999 is not listed for 100")], None),
    ([done("unlisted_id", "999")], "never read"),
    ([READ, done("unlisted_id", "999")], "never looked"),
    ([READ, FIND, done("other_account", "999")], "lookup says otherwise"),
    ([READ, FIND, done("unlisted_id", "999", "should be 12345")], "no tool returned: 12345"),
    ([READ, done("ok", "100")], "no DIRECT line has this ID"),
    ([READ, done("no_direct_line")], "there is one"),
    ([READ, done("not_checked")], "unread"),
])
def test_guard(calls, held):
    s = snap({"pub.com": f"{P}, 999, DIRECT"})
    s.sellers[0]["seller_id"] = "100"
    run = investigate(s, s.sellers[0], chat=script(*calls))
    got = guard(s, s.sellers[0], run)
    assert (got == []) if held is None else any(held in g for g in got), got


def test_agent_that_never_submits_is_held():
    s = snap({"pub.com": ""})
    run = investigate(s, s.sellers[0], chat=lambda m: {"role": "assistant", "content": "thinking"}, max_steps=3)
    assert run["answer"] is None and guard(s, s.sellers[0], run) == ["no valid answer"]


def test_html_is_not_an_ads_file():
    assert is_page("\n<!DOCTYPE html><html>") and not is_page("google.com, pub-1, DIRECT")
