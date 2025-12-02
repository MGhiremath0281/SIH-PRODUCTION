import re
from urllib.parse import urlparse

PHONE_RE = re.compile(r'(?:\+?\d{1,3}[-.\s]?)?(?:\d{2,4}[-.\s]?){2,5}\d{2,4}')
EMAIL_RE = re.compile(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+')
URL_RE = re.compile(
    r'(?i)\b((?:https?://|www\.)[^\s<>"]+|(?:[a-z0-9\-\_]+\.)+[a-z]{2,6}(?:/[^\s<>"]*)?)'
)

def extract_phones(text):
    if not text:
        return []
    matches = PHONE_RE.findall(text)
    cleaned = {re.sub(r'[^0-9+]', '', m) for m in matches if len(re.sub(r'[^0-9]', '', m)) > 6}
    return list(cleaned)

def extract_emails(text):
    return list(set(EMAIL_RE.findall(text))) if text else []

def extract_urls(text):
    if not text:
        return []
    matches = URL_RE.findall(text)
    urls = set()
    for m in matches:
        url = m if m.startswith("http") else f"http://{m}"
        urls.add(url)
    return list(urls)

def extract_names_for_contact(record):
    names = []
    if getattr(record, "name", None):
        names.append(record.name)
    return names
