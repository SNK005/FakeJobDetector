"""Rule-based recruitment-scam warning signs (independent of the ML model).

This module NEVER imports or calls the model. Its rules are hand-written from public job-seeker
safety guidance (U.S. FTC "Job Scams"; Indeed "Guidelines for a safe job search"), not learned from
the dataset, and they were not tuned on the test set. A match means "this text contains a known
warning sign"; it is not a prediction and it is NOT a reason for the model's score.

Negation handling: a match is ignored (and reported separately as "ignored_negated") when, inside the
same clause, a negation word appears shortly BEFORE it ("We never charge recruitment fees", "do not
send your bank details") or a negating phrase follows it ("fees are not required", "fee is waived").
Clauses end at . ! ? ; : , newlines and the word "but", so "No experience needed. Pay a $50 fee" and
"No experience, just pay a registration fee" are still flagged.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

RULES_VERSION = "rules-v1"
TEXT_FIELDS = ["title", "company_profile", "description", "requirements", "benefits"]

CATEGORIES = {
    "payment_request": "Asks the job seeker to pay",
    "financial_details": "Asks for bank or card details",
    "money_handling": "Asks the job seeker to move money or cash cheques",
    "identity_data": "Asks for identity documents or numbers",
    "contact_method": "Unusual contact method",
    "unrealistic_offer": "Unrealistic promise",
}


@dataclass(frozen=True)
class Rule:
    id: str
    category: str
    severity: str          # "high" = serious warning sign; "medium" = worth checking
    title: str
    explanation: str
    pattern: re.Pattern


def _r(p: str) -> re.Pattern:
    return re.compile(p, re.IGNORECASE)


_FEE_WORDS = r"(?:fee|fees|charge|charges|deposit|payment)"
RULES: list[Rule] = [
    Rule("named_fee", "payment_request", "high", "Recruitment, registration or training fee",
         "The posting mentions a fee for registration, recruitment, training, a starter kit or similar. "
         "Legitimate employers do not normally ask applicants to pay to get a job.",
         _r(r"\b(?:registration|recruitment|application|processing|training|placement|onboarding|joining|"
            r"enrol(?:l)?ment|membership|visa|interview|starter[- ]?kit|admin(?:istration|istrative)?|"
            rf"background[- ]check|equipment|certification)\s+{_FEE_WORDS}\b")),
    Rule("upfront_payment", "payment_request", "high", "Upfront payment or deposit",
         "The posting asks for money in advance (an upfront payment, deposit or fee).",
         _r(rf"\b(?:up[- ]?front|advance|refundable|security)\s+{_FEE_WORDS}\b|"
            rf"\bpay\s+(?:a|an|the|us|our)?\s*(?:small|one[- ]time|refundable|minimal)?\s*{_FEE_WORDS}\b|"
            r"\bpay\s+(?:for\s+)?(?:your|the)\s+(?:own\s+)?(?:training|starter\s+kit|kit|materials|equipment)\b")),
    Rule("purchase_required", "payment_request", "medium", "Must buy a kit, software or equipment",
         "The posting says you must buy materials, software or equipment, a common pattern in job scams.",
         _r(r"\b(?:purchase|buy)\s+(?:your\s+own\s+|a\s+|the\s+|our\s+)?(?:starter\s+kit|software\s+package|"
            r"training\s+(?:materials?|package|course)|equipment\s+package|kit)\b")),
    Rule("bank_details", "financial_details", "high", "Requests bank or card details",
         "The posting asks for bank account, card or login details. Do not share these before you have "
         "verified the employer and received a written offer.",
         _r(r"\b(?:bank(?:ing)?\s+(?:account\s+)?(?:details|information|info|number|login|credentials|"
            r"password)|(?:bank\s+)?account\s+(?:and\s+)?routing\s+numbers?|routing\s+number|"
            r"(?:credit|debit)\s+card\s+(?:details|number|information|info)|online\s+banking\s+(?:login|details|password)|"
            r"\bpin\s+(?:number|code))\b")),
    Rule("bank_account_mention", "financial_details", "medium", "Mentions a bank account",
         "The posting mentions a bank account. Payroll set-up after hiring is normal, but be careful if it is "
         "requested before a verified offer.",
         _r(r"\bbank\s+accounts?\b")),
    Rule("money_transfer", "money_handling", "high", "Transfer money, gift cards or wire services",
         "The posting involves sending or forwarding money, gift cards or wire transfers.",
         _r(r"\b(?:wire|transfer|send|forward|remit)\s+(?:the\s+|your\s+|any\s+)?(?:money|funds|payments?|cash)\b|"
            r"\bwestern\s+union\b|\bmoney\s?gram\b|\bgift\s+cards?\b|\bmoney\s+transfers?\b")),
    Rule("cheque_handling", "money_handling", "high", "Deposit or cash a cheque",
         "The posting involves depositing or cashing a cheque, a known fake-cheque scam pattern.",
         _r(r"\b(?:deposit|cash)\s+(?:a|the|this|our)\s+(?:check|cheque)s?\b|\b(?:check|cheque)s?\s+(?:to\s+)?"
            r"(?:deposit|cash)\b")),
    Rule("identity_documents", "identity_data", "high", "Requests identity numbers or documents",
         "The posting asks for identity information such as a social security number, passport or ID copy. "
         "Share these only after verifying the employer.",
         _r(r"\b(?:social\s+security\s+(?:number|no\.?|card)|ssn|national\s+insurance\s+number|"
            r"passport\s+(?:number|copy|details|scan|photo)|copy\s+of\s+(?:your\s+)?(?:passport|id|"
            r"driver'?s\s+licen[cs]e|identity\s+card|national\s+id)|driver'?s\s+licen[cs]e\s+number|"
            r"date\s+of\s+birth)\b")),
    Rule("messaging_app", "contact_method", "medium", "Contact through a messaging app",
         "The posting directs applicants to a chat or messaging app (e.g. WhatsApp, Telegram). Many scams "
         "move conversations to these apps.",
         _r(r"\b(?:whats\s?app|telegram|wechat|viber|signal\s+app|kik\s+messenger|google\s+hangouts?)\b")),
    Rule("personal_email", "contact_method", "medium", "Personal email address",
         "The posting uses a free personal email address instead of a company domain.",
         _r(r"\b[\w.+-]+@(?:gmail|yahoo|ymail|hotmail|outlook|live|aol|icloud|protonmail|gmx)\.[a-z.]{2,6}\b")),
    Rule("no_interview", "unrealistic_offer", "medium", "Hiring without an interview",
         "The posting promises hiring without an interview or immediately.",
         _r(r"\bno\s+interviews?\s+(?:required|needed|necessary)\b|\bwithout\s+(?:an?\s+)?interview\b|"
            r"\bhired\s+(?:immediately|instantly|on\s+the\s+spot|same\s+day)\b|"
            r"\binterview\s+(?:will\s+be\s+)?(?:conducted\s+)?(?:via|over|through|on)\s+(?:text|chat|instant\s+messag\w*|"
            r"whats\s?app|telegram)\b")),
    Rule("income_promise", "unrealistic_offer", "medium", "Daily or weekly income promise",
         "The posting promises a specific amount of money per day or week, or guaranteed / easy income.",
         _r(r"\b(?:earn|make)\s+(?:up\s+to\s+|over\s+|at\s+least\s+)?(?:\$|£|€|usd\s*|rs\.?\s*)?\d[\d,.]*\s*k?\+?\s*"
            r"(?:(?:per|a|an|/|each|every)\s*)?(?:day|week|daily|weekly)\b|"
            r"\bguaranteed\s+(?:income|pay|salary|earnings|money)\b|\b(?:easy|quick|fast)\s+(?:money|cash)\b|"
            r"\bget\s+rich\b")),
]

_NEGATORS = {"no", "not", "never", "none", "without", "dont", "don't", "doesnt", "doesn't", "wont", "won't",
             "cannot", "can't", "cant", "nor", "neither", "nobody", "zero"}
_NEG_EXCEPTIONS = re.compile(r"\b(?:not\s+hesitate|don'?t\s+hesitate|not\s+only|no\s+problem|"
                             r"no\s+matter|never\s+miss)\b", re.IGNORECASE)
_AFTER_NEGATION = re.compile(r"^\W*(?:\w+\W+){0,3}?(?:is|are|will\s+be|was|be)?\s*(?:not\s+(?:required|needed|necessary|"
                             r"charged|requested|asked)|never\b|waived|free\s+of\s+charge|refunded)", re.IGNORECASE)
_CLAUSE_END = re.compile(r"[.!?;:,\n]|\bbut\b|\bhowever\b", re.IGNORECASE)
_WORD = re.compile(r"[a-z']+", re.IGNORECASE)
NEGATION_WINDOW = 7          # words before a match that are checked for a negation


def _clause_bounds(text: str, start: int, end: int) -> tuple[int, int]:
    left = 0
    for m in _CLAUSE_END.finditer(text, 0, start):
        left = m.end()
    m = _CLAUSE_END.search(text, end)
    return left, (m.start() if m else len(text))


def is_negated(text: str, start: int, end: int) -> bool:
    """True if the match text[start:end] is negated inside its clause."""
    left, right = _clause_bounds(text, start, end)
    before = _NEG_EXCEPTIONS.sub(" ", text[left:start])
    words = [w.lower() for w in _WORD.findall(before)][-NEGATION_WINDOW:]
    if any(w in _NEGATORS for w in words):
        return True
    return bool(_AFTER_NEGATION.match(text[end:right]))


def _drop_overlaps(items: list[dict], sev_order: dict) -> list[dict]:
    """If two matches of the same category overlap in the same field (e.g. "bank account details" matches
    both bank rules), keep only the more severe one (or the earlier rule when equally severe)."""
    rule_pos = {r.id: i for i, r in enumerate(RULES)}
    ranked = sorted(items, key=lambda w: (sev_order[w["severity"]], rule_pos[w["rule_id"]]))
    kept: list[dict] = []
    for w in ranked:
        if not any(k["field"] == w["field"] and k["category"] == w["category"] and w["start"] < k["end"]
                   and k["start"] < w["end"] for k in kept):
            kept.append(w)
    return kept


def check_posting(posting: dict) -> dict:
    """Run every rule on the raw text fields of one posting. Returns warnings (not negated), negated
    mentions that were ignored, and whether serious (high-severity) warnings were found."""
    warnings, ignored = [], []
    for field in TEXT_FIELDS:
        text = posting.get(field) or ""
        if not isinstance(text, str) or not text.strip():
            continue
        for rule in RULES:
            last_end = -1
            for m in rule.pattern.finditer(text):
                if m.start() < last_end:
                    continue
                last_end = m.end()
                item = {"rule_id": rule.id, "category": rule.category, "category_label": CATEGORIES[rule.category],
                        "severity": rule.severity, "title": rule.title, "explanation": rule.explanation,
                        "field": field, "start": m.start(), "end": m.end(), "matched_text": m.group(0),
                        "source": "rule"}
                (ignored if is_negated(text, m.start(), m.end()) else warnings).append(item)
    sev_order = {"high": 0, "medium": 1}
    warnings, ignored = _drop_overlaps(warnings, sev_order), _drop_overlaps(ignored, sev_order)
    warnings.sort(key=lambda w: (sev_order[w["severity"]], TEXT_FIELDS.index(w["field"]), w["start"]))
    return {"rules_version": RULES_VERSION, "source": "rule", "warnings": warnings, "ignored_negated": ignored,
            "n_high": sum(w["severity"] == "high" for w in warnings),
            "n_medium": sum(w["severity"] == "medium" for w in warnings),
            "note": "Rule-based warning signs are checked separately from the model and are not used by it."}
