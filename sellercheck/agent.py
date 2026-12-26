"""An agent that investigates one account with tools, and a guard that checks its answer.

It never changes a file or contacts anyone. Its answer is queued for a person or held.
"""
import json
import os
import pathlib
import re
import urllib.request

from .rules import direct_line

MODEL = os.environ.get("SELLERCHECK_MODEL", "heretic4b")
THINK = os.environ.get("SELLERCHECK_THINK", "0") == "1"
SKILL = pathlib.Path(__file__).with_name("SKILL.md").read_text(encoding="utf-8")
VERDICTS = ["ok", "unlisted_id", "other_account", "no_direct_line", "not_checked"]


def tool(name, text, **props):
    return {"type": "function", "function": {"name": name, "description": text, "parameters": {
        "type": "object", "properties": props, "required": list(props)}}}


TOOLS = [
    tool("read_lines", "Lines for this platform in a domain's ads.txt and app-ads.txt", domain={"type": "string"}),
    tool("find_account", "Who owns an account ID in the platform's list", id={"type": "string"}),
    tool("submit", "Finish with a verdict", verdict={"type": "string", "enum": VERDICTS},
         cited_id={"type": "string"}, note={"type": "string"}),
]


def ollama(messages):
    body = {"model": MODEL, "messages": messages, "tools": TOOLS, "stream": False, "think": THINK,
            "options": {"temperature": 0, "seed": 7, "num_ctx": 4096, "num_predict": 1200}}
    req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)["message"]


def run_tool(snap, name, args):
    if name == "read_lines":
        lines = snap.lines(str(args.get("domain", "")).strip().lower())
        if lines is None:
            return "Files could not be read."
        # Long files repeat the same reseller many times. Keep DIRECT lines first.
        lines = sorted(lines, key=lambda l: l["rel"] != "DIRECT")
        return "\n".join(f"{l['file']} line {l['n']}: ID {l['id']} {l['rel']}" for l in lines[:12]) or "Files were read. No line names this platform."
    if name == "find_account":
        got = snap.by_id.get(str(args.get("id", "")).strip())
        return "; ".join(f"ID {s['seller_id']}: {s['name']}, {s['domain']}, {s['seller_type']}" for s in got) if got else "This ID is not in the platform's list."
    return "Unknown tool."


def investigate(snap, seller, chat=ollama, max_steps=6):
    """Run the agent on one seller. Returns its answer and the full trace."""
    messages = [{"role": "system", "content": SKILL}, {"role": "user", "content":
                f"Platform: {snap.platform}\nPublisher: {seller['name']}\nDomain: {seller['domain']}\nListed ID: {seller['seller_id']}"}]
    trace = []
    for _ in range(max_steps):
        msg = chat(messages)
        messages.append(msg)
        calls = msg.get("tool_calls") or []
        if not calls:
            trace.append({"said": msg.get("content", "")[:300]})
            messages.append({"role": "user", "content": "Use a tool, or finish with submit."})
            continue
        for c in calls:
            name, args = c["function"]["name"], c["function"]["arguments"]
            if name == "submit":
                trace.append({"tool": name, "args": args})
                return {"answer": args, "trace": trace}
            result = run_tool(snap, name, args)
            trace.append({"tool": name, "args": args, "result": result})
            messages.append({"role": "tool", "tool_name": name, "content": result})
    return {"answer": None, "trace": trace}


def guard(snap, seller, run):
    """Reasons to hold an answer. Uses only the trace and simple facts, never the rule verdict."""
    a = run["answer"]
    if not a or a.get("verdict") not in VERDICTS:
        return ["no valid answer"]
    held, sid = [], seller["seller_id"]
    seen = " ".join(t["result"] for t in run["trace"] if "result" in t)
    known = set(re.findall(r"\bID (\S+?):? ", seen + " ")) | {sid}
    read = [t for t in run["trace"] if t.get("tool") == "read_lines" and str(t["args"].get("domain", "")).lower() == seller["domain"]]
    cited = str(a.get("cited_id", "")).strip()
    invented = [i for i in re.findall(r"\b\d{4,}\b", cited + " " + a.get("note", "")) if i not in known]
    if invented:
        held.append("names an ID no tool returned: " + ", ".join(sorted(set(invented))))
    if not read:
        held.append("never read the publisher's files")
        return held
    got = read[-1]["result"]
    direct = re.findall(r"ID (\S+) DIRECT", got)
    v = a["verdict"]
    if (v == "not_checked") != (got == "Files could not be read."):
        held.append("confuses unread files with a finding")
    elif v == "ok" and sid not in direct:
        held.append("says ok, but no DIRECT line has this ID")
    elif v not in ("ok", "not_checked") and sid in direct:
        held.append("reports a problem, but a DIRECT line has this ID")
    elif v == "no_direct_line" and direct:
        held.append("says there is no DIRECT line, but there is one")
    elif v in ("unlisted_id", "other_account"):
        looked = {str(t["args"].get("id", "")).strip(): t["result"] for t in run["trace"] if t.get("tool") == "find_account"}
        if cited not in direct:
            held.append("cites an ID that is not on a DIRECT line")
        elif cited not in looked:
            held.append("never looked the ID up")
        elif (v == "unlisted_id") != looked[cited].startswith("This ID is not"):
            held.append("the lookup says otherwise")
    return held


def suggestion(snap, seller, verdict):
    """The change a person should consider. Written by code, so its IDs cannot be wrong."""
    line = direct_line(snap, seller["seller_id"])
    return {
        "unlisted_id": f"Confirm which ID is live. Then either list the ID in the publisher's file, or ask {seller['domain']} to replace it with: {line}",
        "other_account": f"Confirm whether {seller['domain']} sells through the other account. If not, ask for: {line}",
        "no_direct_line": f"If account {seller['seller_id']} is active, ask {seller['domain']} to add: {line}. If not, remove it from the list.",
    }.get(verdict, "")
