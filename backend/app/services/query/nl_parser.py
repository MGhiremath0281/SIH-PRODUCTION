import re

# Maps target terms to DB domains
TARGET_MAP = {
    "chat": ["chat", "message", "messages", "chats", "sms", "whatsapp"],
    "call": ["call", "calls", "phonecall", "phone call", "voice"],
    "media": ["media", "photo", "image", "video", "gallery", "file"],
    "contact": ["contact", "contacts", "phonebook"],
    "evidence": ["evidence", "threat", "keyword"]
}

# Common threat categories → for auto expansion
THREAT_KEYWORDS = {
    "weapons": ["weapon", "gun", "pistol", "rifle", "ak47", "knife", "grenade", "ammo", "ammunition"],
    "drugs": ["drug", "cocaine", "heroin", "weed", "ganja"],
    "money": ["money", "transaction", "cash", "funds", "payment"],
    "violence": ["kill", "attack", "bomb", "murder", "fight"]
}


def detect_target(query: str):
    q = query.lower()
    for target, synonyms in TARGET_MAP.items():
        for word in synonyms:
            if word in q:
                return target
    return None  # search all


def extract_keywords(query: str):
    words = query.lower().split()

    # Expand threat categories → weapons → gun, pistol, knife...
    expanded = []
    for w in words:
        if w in THREAT_KEYWORDS:
            expanded.extend(THREAT_KEYWORDS[w])
            continue
        expanded.append(w)

    # Remove noise words
    cleaned = [
        w for w in expanded
        if w not in ["show", "me", "find", "all", "about", "related", "the", "to"]
    ]
    return cleaned
