"""Job-seeker safety guidance, selected from the warning categories found and the risk level.

The advice is general safety guidance written from public sources (U.S. FTC "Job Scams",
consumer.ftc.gov/articles/job-scams; Indeed "Guidelines for a safe job search"). It is advice, not a
classification, and it does not claim that the posting is a scam.
"""
from __future__ import annotations

GUIDANCE_VERSION = "guidance-v1"
SOURCES = {
    "ftc": {"name": "U.S. Federal Trade Commission — Job Scams", "url": "https://consumer.ftc.gov/articles/job-scams"},
    "indeed": {"name": "Indeed — Guidelines for a safe job search",
               "url": "https://www.indeed.com/help/job-seekers/articles/216354123-guidelines-for-a-safe-job-search"},
}

BY_CATEGORY = {
    "payment_request": {"title": "Do not pay to get a job",
                        "text": "Do not pay fees for registration, training, equipment or a starter kit to be hired. "
                                "Ask the employer to explain any cost in writing and verify the company first.",
                        "sources": ["ftc", "indeed"]},
    "financial_details": {"title": "Protect your bank and card details",
                          "text": "Do not share bank, card or online-banking details until you have verified the "
                                  "employer and received a written job offer. Payroll details are normally collected "
                                  "after hiring, through the company's official process.",
                          "sources": ["ftc", "indeed"]},
    "money_handling": {"title": "Never move money for an employer",
                       "text": "Do not deposit cheques and send money back, buy gift cards, or forward payments. "
                               "A cheque can bounce days after the money seems available, and you may have to repay it.",
                       "sources": ["ftc", "indeed"]},
    "identity_data": {"title": "Be careful with identity information",
                      "text": "Do not send your social security number, passport or ID copies before you have "
                              "verified the employer and the role through an independent source.",
                      "sources": ["ftc"]},
    "contact_method": {"title": "Check how the employer contacts you",
                       "text": "Be cautious if the employer uses only chat apps or a free personal email address. "
                               "Find the company's official contact details yourself and confirm the job with them.",
                       "sources": ["indeed"]},
    "unrealistic_offer": {"title": "Be wary of offers that seem too good",
                          "text": "High pay for little work, guaranteed income or hiring without an interview are "
                                  "common warning signs. Ask for a proper interview and a written offer.",
                          "sources": ["ftc", "indeed"]},
}

BY_RISK = {
    "high": {"title": "Verify before you reply",
             "text": "The model rates this posting as high risk. Do not send money or personal details. Research the "
                     "company independently before responding.", "sources": ["ftc"]},
    "uncertain": {"title": "Review this posting carefully",
                  "text": "The model is uncertain about this posting. Check the company's website, reviews and official "
                          "contact details before applying.", "sources": ["ftc", "indeed"]},
    "low": {"title": "Low risk is not a guarantee",
            "text": "The model misses some fraudulent postings. Still confirm the employer exists and never pay to apply.",
            "sources": ["ftc"]},
}

GENERAL = [
    {"title": "Research the company", "text": "Search the company name with words like \"scam\", \"review\" or "
     "\"complaint\", and check that its website and contact details match the posting.", "sources": ["ftc", "indeed"]},
    {"title": "Report suspected fraud", "text": "If you believe a posting is a scam, report it to the job site and, in "
     "the U.S., to the FTC at ReportFraud.ftc.gov (or your local consumer-protection authority).", "sources": ["ftc"]},
]


def build_guidance(risk_level: str, warning_categories: list[str]) -> dict:
    """Ordered guidance: first the advice for each warning category found (rule-based), then the advice
    for the model's risk level, then general steps. Each item states what triggered it."""
    items = []
    for cat in dict.fromkeys(warning_categories):          # unique, order kept
        if cat in BY_CATEGORY:
            items.append({**BY_CATEGORY[cat], "trigger": "rule", "category": cat})
    items.append({**BY_RISK[risk_level], "trigger": "risk", "category": risk_level})
    items.extend({**g, "trigger": "general", "category": None} for g in GENERAL)
    return {"items": items, "sources": SOURCES, "version": GUIDANCE_VERSION,
            "note": "General safety advice; it does not state that this posting is a scam."}
