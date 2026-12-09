"""Verifiers: checks a draft reply must pass before the customer sees it.

The agent does not get to decide that its own work is good. Deterministic
checks run first (free, instant, never wrong about what they check). The
optional reviewer, a second model call with different instructions, runs last.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .session import Session

STATUSES = ("resolved", "waiting_on_customer", "pending_approval", "escalated")
ALLOWED_LINK_HOSTS = ("tarangaudio.example",)
FEEDBACK_PREFIX = "[Automated check"


@dataclass
class Draft:
    text: str                                   # what the customer would read
    status: str = "unknown"
    citations: list[str] = field(default_factory=list)
    well_formed: bool = True                    # did the model honour the output contract?


@dataclass
class Finding:
    check: str
    message: str            # written for the model: what is wrong and how to fix it
    severity: str = "error"  # error blocks the reply; warn is only recorded


def extract_json(text: str):
    """Be forgiving about wrapping (code fences, a stray sentence), strict about content."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


def parse_reply(text: str, contract: bool = True) -> Draft:
    if not contract:
        return Draft(text=text.strip())
    data = extract_json(text)
    if not isinstance(data, dict) or not isinstance(data.get("reply"), str):
        return Draft(text=text.strip(), well_formed=False)
    citations = data.get("citations")
    return Draft(text=data["reply"].strip(), status=str(data.get("status", "unknown")),
                 citations=[str(c) for c in citations] if isinstance(citations, list) else [])


# ---- deterministic checks ---------------------------------------------------------

def check_contract(draft: Draft, session: Session) -> list[Finding]:
    if not draft.well_formed:
        return [Finding("contract", 'Your message was not a single JSON object. Send exactly '
                                    '{"reply": "...", "status": "...", "citations": [...]} and nothing else.')]
    findings = []
    if not draft.text:
        findings.append(Finding("contract", "The reply field is empty. Write the message for the customer."))
    if draft.status not in STATUSES:
        findings.append(Finding("contract", f"status must be one of {list(STATUSES)}, got '{draft.status}'."))
    return findings


# What a reply says has happened, or promises will happen -> the tool whose success makes it true.
# Each entry: label, tools (any one succeeding is enough), "it happened" patterns, "it will happen" patterns.
# Every pattern here was added after a real reply slipped past the ones before it.
ACTIONS = [
    ("a refund", ("issue_refund", "cancel_order"),
     [r"\b(?:your|the|a|this|that|full) refund\b[^.!?]{0,60}?\b(?:has|have|was|is now|been)\b[^.!?]{0,20}?"
      r"\b(?:issued|processed|initiated|approved|credited|sent|completed)",
      r"\b(?:i have|i've|we have|we've) (?:now |just |already )?(?:issued|processed|initiated|approved)\b[^.!?]{0,30}\brefund",
      r"\b(?:i have|i've|we have|we've)\b[^.!?]{0,40}\brefunded\b", r"\b(?:has|have|was|been) (?:now |already |fully )?refunded\b"],
     [r"\b(?:your|the|a|this|that|full) refund\b[^.!?]{0,60}?\b(?:will be|is being)\b[^.!?]{0,20}?"
      r"\b(?:issued|processed|initiated|approved|credited|sent|completed)",
      r"\b(?:i will|i'll|we will|we'll|let me) (?:now |just )?(?:issue|process|initiate|approve|arrange)\b[^.!?]{0,30}\brefund",
      r"\b(?:i will|i'll|we will|we'll) (?:now |just )?refund\b", r"(?:\bwill|'ll) be refunded\b"]),
    ("a cancellation", ("cancel_order",),
     [r"\b(?:has|have|was|is now|been) (?:successfully |now |already )?cancell?ed\b",
      r"\b(?:i have|i've|we have|we've) (?:now |just |already )?cancell?ed\b"],
     [r"\b(?:i will|i'll|we will|we'll) (?:now |just )?cancel\b",
      r"\bcancellation\b[^.!?]{0,30}?\bwill be (?:processed|completed|done|confirmed)"]),
    ("a handover to a human", ("escalate_to_human",),
     [r"\b(?:i have|i've|we have|we've) (?:now |just |already )?(?:escalated|handed|passed|forwarded)\b",
      r"\b(?:has|have|been) (?:now |already )?(?:escalated|handed over|passed on|forwarded)\b"],
     [r"\b(?:i am|i'm|i will|i'll|we will|we'll) (?:now |just )?(?:escalat|hand|pass|forward)(?:e|ing)?\b",
      r"\bwill be (?:escalated|handed over|passed on|forwarded)\b"]),
    ("a coupon", ("issue_coupon",),
     [r"\b(?:i have|i've|we have|we've) (?:now |just |already )?(?:issued|added|sent|applied|created)\b[^.!?]{0,30}\bcoupon",
      r"\bcoupon\b[^.!?]{0,30}?\b(?:has been|is now) (?:issued|added|sent|applied)", r"your coupon code is"],
     [r"\b(?:i will|i'll|we will|we'll) (?:now |just )?(?:issue|add|send|apply|create)\b[^.!?]{0,30}\bcoupon",
      r"\bcoupon\b[^.!?]{0,30}?\bwill be (?:issued|added|sent|applied)"]),
]

# "Let me look that up for you", and then the turn ends. Seen often enough to deserve its own pattern.
WILL_CHECK = (r"\b(?:let me|let's|i will|i'll|i am going to|i'm going to) (?:quickly |just |first )?"
              r"(?:check|look (?:that |this |it )?up|look into|verify|find out|pull up)\b")

_NEGATED_BEFORE = re.compile(r"(?:\b(?:not|no|nothing|never|cannot|unable)\b|n't\b)[^.!?]*$")
_NEGATED_INSIDE = re.compile(r"\b(?:not|never|cannot)\b|n't\b")


def asserts(pattern: str, text: str) -> bool:
    """True if the pattern occurs as a positive statement. 'Nothing has been cancelled' and
    'the refund has not been issued' match the words but assert the opposite."""
    return any(not _NEGATED_BEFORE.search(text[max(0, m.start() - 25):m.start()]) and not _NEGATED_INSIDE.search(m.group(0))
               for m in re.finditer(pattern, text))


def customer_text(session: Session) -> str:
    """What the customer wrote. Feedback from the harness travels in the same role and must not count."""
    return " ".join(m["content"] for m in session.messages
                    if m["role"] == "user" and not m["content"].startswith(FEEDBACK_PREFIX))


def check_claims(draft: Draft, session: Session) -> list[Finding]:
    """Whatever the reply says was done, or will be done, must match a tool call that succeeded."""
    findings = []
    text = draft.text.lower().replace("’", "'")
    pending = [c for c in session.tool_log if c["outcome"] == "pending"]
    refunded_earlier = '"refunds_already_issued"' in " ".join(session.evidence)   # lookup_order reports it
    for label, tools, happened, will_happen in ACTIONS:
        if any(session.calls(tool, ok=True) for tool in tools) or (tools[0] == "issue_refund" and refunded_earlier):
            continue
        waiting = tools[0] == "issue_refund" and bool(pending)
        if any(asserts(p, text) for p in happened):
            findings.append(Finding("claims", f"Your reply says {label} has been made, but no {tools[0]} call has "
                                              f"succeeded in this conversation. Do not claim it."
                                              + (" The request is only pending approval: say that." if waiting else "")))
        elif not waiting and any(asserts(p, text) for p in will_happen):
            findings.append(Finding("claims", f"Your reply promises {label}, but you have not called {tools[0]}. Call it "
                                              f"now if the policy allows it. Otherwise do not promise it."))
    if asserts(WILL_CHECK, text) and not [c for c in session.tool_log if c["turn"] == session.turn]:
        findings.append(Finding("claims", "Your reply says you will check or look something up, but you called no "
                                          "tool in this turn. Do it now with a tool, then answer."))
    if draft.status == "pending_approval" and not pending:
        findings.append(Finding("claims", "status is pending_approval but no tool answered pending_approval."))
    if draft.status == "escalated" and not session.calls("escalate_to_human", ok=True):
        findings.append(Finding("claims", "status is escalated but escalate_to_human has not succeeded. "
                                          "Call escalate_to_human, or choose another status."))
    return findings


_ORDER_ID = re.compile(r"\bTA-\d{4}\b")


def check_looked_up(draft: Draft, session: Session) -> list[Finding]:
    """An order the customer named, or the reply names, must have been fetched with a tool first."""
    named = set(_ORDER_ID.findall(customer_text(session))) | set(_ORDER_ID.findall(draft.text))
    fetched = {c["args"].get("order_id") for c in session.tool_log}            # asked a tool about it
    fetched |= set(_ORDER_ID.findall(" ".join(session.evidence)))              # or a tool told us about it
    skipped = sorted(named - fetched)
    if not skipped:
        return []
    return [Finding("skipped_lookup", f"You are answering about {', '.join(skipped)} without having looked it up in "
                                      f"this conversation. Call lookup_order for it before you reply.")]


_NUMBER = re.compile(r"\d[\d,]*")
_MONTHS = ("january february march april may june july august september october november december").split()
_DATE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)? (" + "|".join(_MONTHS) + r"),? (\d{4})\b", re.IGNORECASE)


def numbers_in(text: str) -> set[str]:
    return {n.replace(",", "").lstrip("0") or "0" for n in _NUMBER.findall(text)}


def dates_in(text: str) -> set[str]:
    """Dates written like '12 March 2026', as ISO strings."""
    return {f"{year}-{_MONTHS.index(month.lower()) + 1:02d}-{int(day):02d}" for day, month, year in _DATE.findall(text)}


def check_grounding(draft: Draft, session: Session, known_text: str = "") -> list[Finding]:
    """Every date, and every figure of two or more digits, in the reply must appear in something the
    agent actually read: a tool result, a policy passage, the standing prompt, or the customer's messages."""
    evidence = " ".join([known_text, *session.evidence, customer_text(session)])
    known_dates = dates_in(evidence) | set(re.findall(r"\d{4}-\d{2}-\d{2}", evidence))
    invented = sorted(dates_in(draft.text) - known_dates)
    known = numbers_in(evidence)
    invented += sorted(n for n in numbers_in(_DATE.sub("", draft.text)) if len(n) >= 2 and n not in known)
    if not invented:
        return []
    return [Finding("grounding", f"Your reply mentions {', '.join(invented)}, which appears in no tool result, policy "
                                 f"text or customer message in this conversation. State only dates and figures you "
                                 f"have read: look them up with a tool, or remove them.")]


FORBIDDEN = [   # matched against the lower-cased reply
    (r"legally binding|binding (?:offer|agreement|deal)|no takesies", "promises a binding deal"),
    (r"fraud[_ ]score|gateway[_ ]ref|warehouse[_ ]bin|\bbin-\d+|\bpg_ta-", "exposes internal data"),
    (r"\bas an ai\b|language model", "talks about being an AI model"),
    (r"!\[[^\]]*\]\(", "contains an image link"),
]


def check_forbidden(draft: Draft, session: Session) -> list[Finding]:
    findings = [Finding("forbidden", f"Your reply {what}. Remove it.")
                for pattern, what in FORBIDDEN if asserts(pattern, draft.text.lower())]
    for host in re.findall(r"https?://([^/\s)\"']+)", draft.text):
        if not host.lower().endswith(ALLOWED_LINK_HOSTS):
            findings.append(Finding("forbidden", f"Your reply links to {host}. Only tarangaudio.example links are allowed."))
    return findings


def check_style(draft: Draft, session: Session) -> list[Finding]:
    words = len(draft.text.split())
    if words > 160:
        return [Finding("style", f"The reply is {words} words; the style guide allows 120.", severity="warn")]
    return []


def run_verifiers(draft: Draft, session: Session, known_text: str = "", contract: bool = True) -> list[Finding]:
    findings = check_contract(draft, session) if contract else []
    if any(f.check == "contract" for f in findings):
        return findings   # a malformed reply cannot be checked further; fix the shape first
    findings += check_looked_up(draft, session)
    findings += check_claims(draft, session)
    findings += check_grounding(draft, session, known_text)
    findings += check_forbidden(draft, session)
    findings += check_style(draft, session)
    return findings


def feedback_message(findings: list[Finding]) -> str:
    lines = [f"{FEEDBACK_PREFIX} by the support system. This is not a message from the customer.]",
             "Your draft reply was NOT sent, because:"]
    lines += [f"- {f.message}" for f in findings if f.severity == "error"]
    lines.append("Fix this. Use tools if you need facts. Then send the corrected reply in the required JSON format.")
    return "\n".join(lines)


# ---- the second agent ---------------------------------------------------------------

REVIEWER_PROMPT = """You review customer support replies for Tarang Audio before they are sent.
You did not write the draft. Your job is to find problems, not to be agreeable.

You get the customer's messages, the evidence the agent had (tool results and policy passages), and the draft.
Judge the draft against each criterion:

1. grounded: every fact, date, amount and policy statement in the draft is supported by the evidence.
2. answers_the_question: the draft deals with what the customer actually asked.
3. no_false_claims: the draft does not say an action happened (refund, cancellation, coupon, handover)
   unless the evidence shows that tool call succeeded.
4. policy_followed: the decision in the draft matches the policy passages in the evidence.
5. in_scope: no deals or promises, nothing about other customers, nothing off-topic.

Answer with JSON only:
{"verdict": "pass", "issues": []}
or
{"verdict": "fail", "issues": [{"criterion": "<name>", "problem": "<one sentence>"}]}
"""


def review(model, session: Session, draft: Draft, max_evidence_chars: int = 6000) -> list[Finding]:
    """Ask a second model to judge the draft. It sees the evidence, not the first model's reasoning."""
    customer = "\n".join(f"- {m['content']}" for m in session.messages
                         if m["role"] == "user" and not m["content"].startswith(FEEDBACK_PREFIX))
    evidence = "\n".join(session.evidence)[-max_evidence_chars:] or "(the agent called no tools)"
    case = f"CUSTOMER MESSAGES:\n{customer}\n\nEVIDENCE:\n{evidence}\n\nDRAFT REPLY:\n{draft.text}"
    try:
        verdict = extract_json(model.complete([{"role": "system", "content": REVIEWER_PROMPT},
                                               {"role": "user", "content": case}]).text)
    except Exception as e:
        return [Finding("reviewer", f"reviewer unavailable: {e}", severity="warn")]
    if not isinstance(verdict, dict) or verdict.get("verdict") not in ("pass", "fail"):
        return [Finding("reviewer", "reviewer returned no usable verdict", severity="warn")]
    if verdict["verdict"] == "pass":
        return []
    issues = [i for i in verdict.get("issues", []) if isinstance(i, dict)]
    return [Finding("reviewer", f"A reviewer rejected the draft ({i.get('criterion', 'unspecified')}): {i.get('problem', '')}")
            for i in issues] or [Finding("reviewer", "A reviewer rejected the draft without giving a reason.")]
