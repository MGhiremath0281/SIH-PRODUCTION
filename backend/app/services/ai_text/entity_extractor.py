# backend/app/services/ai_text/entity_extractor.py

import re
from typing import Dict, List


def extract_entities(text: str | None) -> Dict[str, List[str]]:
    if not text:
        text = ""

    # emails
    emails = re.findall(r"[\w\.-]+@[\w\.-]+", text)

    # urls
    urls = re.findall(r"https?://\S+", text)

    # ipv4
    ips = re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text)

    # very rough BTC-like pattern
    crypto = re.findall(r"[13][a-km-zA-HJ-NP-Z1-9]{25,34}", text)

    # simple phone numbers (+91..., 10-15 digits)
    phones = re.findall(r"\+?\d{10,15}", text)

    return {
        "emails": emails,
        "urls": urls,
        "ips": ips,
        "crypto": crypto,
        "phones": phones,
    }
