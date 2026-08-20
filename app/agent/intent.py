import re
from typing import Dict, Any


def detect_user_intents(message: str) -> Dict[str, bool]:
    text = message.lower()
    
    is_site_visit = any(kw in text for kw in [
        "site visit", "visit", "visit property", "dekhna hai", "dekhne aana", "book visit", "saturday", "sunday", "visit karna"
    ])
    
    is_human_escalation = any(kw in text for kw in [
        "human", "sales agent", "agent se baat", "call me", "representative", "baat karni hai", "human agent", "talk to human", "talk to sales"
    ])
    
    is_opt_out = any(kw in text for kw in [
        "don't contact", "dont contact", "stop calling", "remove my number", "mat karo call", "don't call", "unsubscribe", "not interested"
    ])
    
    is_email_request = any(kw in text for kw in [
        "send email", "email me", "mail me", "brochure on email", "details on email", "email per bhej"
    ])

    return {
        "site_visit_intent": is_site_visit,
        "human_escalation": is_human_escalation,
        "opt_out": is_opt_out,
        "email_request": is_email_request,
    }
