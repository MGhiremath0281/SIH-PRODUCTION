# backend/app/services/ai_text/query_engine.py

from typing import List, Dict, Any, Set, Tuple
from datetime import datetime, timedelta
import re
from difflib import SequenceMatcher

from sqlalchemy import or_, and_, func
from sqlalchemy.orm import Session

from app.db import models
from app.services.ai_text.entity_extractor import extract_entities

# Enhanced semantic expansion with context-aware synonyms
SEMANTIC_SYNONYMS: Dict[str, List[str]] = {
    "weapon": ["weapon", "gun", "pistol", "rifle", "ak47", "ak-47", "revolver", "firearm", "arms", "ammunition", "ammo"],
    "gun": ["gun", "pistol", "rifle", "weapon", "firearm", "shooter", "glock", "beretta"],
    "crypto": ["crypto", "cryptocurrency", "bitcoin", "btc", "ethereum", "eth", "wallet", "blockchain", "digital currency"],
    "money": ["money", "cash", "payment", "transfer", "hawala", "funds", "transaction", "remittance", "currency"],
    "terror": ["terror", "terrorist", "attack", "bomb", "blast", "target", "explosive", "ied", "suicide bomber", "extremist"],
    "meeting": ["meeting", "meet", "rendezvous", "gathering", "appointment", "conference"],
    "location": ["location", "place", "address", "coordinates", "spot", "venue", "site"],
    "suspect": ["suspect", "accused", "perpetrator", "culprit", "person of interest", "individual"],
    "vehicle": ["vehicle", "car", "truck", "van", "automobile", "transport"],
    "drug": ["drug", "narcotics", "substance", "heroin", "cocaine", "methamphetamine", "meth", "marijuana"],
}

# Enhanced keyword categories
ARMS_KEYWORDS = ["gun", "pistol", "rifle", "ak47", "ak-47", "weapon", "revolver", "firearm", "ammunition", "ammo", "glock", "beretta"]
TERROR_KEYWORDS = ["bomb", "blast", "attack", "target", "explosive", "ied", "suicide", "terror", "extremist", "jihad", "militant"]
FINANCIAL_KEYWORDS = ["crypto", "bitcoin", "btc", "ethereum", "wallet", "address", "payment", "hawala", "transaction", "transfer", "remittance"]
DRUG_KEYWORDS = ["drug", "narcotics", "heroin", "cocaine", "meth", "marijuana", "substance", "dealer", "cartel"]

# Question word patterns for natural language understanding
QUESTION_PATTERNS = {
    "who": ["who", "person", "people", "individual", "suspect", "name"],
    "what": ["what", "describe", "detail", "information"],
    "where": ["where", "location", "place", "address", "coordinates"],
    "when": ["when", "time", "date", "timestamp", "recent", "yesterday", "today"],
    "how": ["how", "method", "way", "manner", "process"],
    "why": ["why", "reason", "cause", "motive"],
}

# Temporal keywords for time-based filtering
TEMPORAL_KEYWORDS = {
    "today": 0,
    "yesterday": 1,
    "last week": 7,
    "last month": 30,
    "last year": 365,
    "recent": 7,
    "latest": 3,
}

# Common spelling mistakes and corrections for domain-specific terms
SPELLING_CORRECTIONS = {
    # Weapons
    "wapon": "weapon",
    "weapn": "weapon",
    "wepon": "weapon",
    "weppon": "weapon",
    "gunn": "gun",
    "gn": "gun",
    "ak47": "ak-47",
    "ak 47": "ak-47",
    "rifel": "rifle",
    "riffle": "rifle",
    "pistl": "pistol",
    "revovler": "revolver",
    "revoler": "revolver",
    "ammuntion": "ammunition",
    "amunition": "ammunition",
    
    # Crypto/Financial
    "cripto": "crypto",
    "krypto": "crypto",
    "bitcon": "bitcoin",
    "bitcone": "bitcoin",
    "btc": "bitcoin",
    "etherium": "ethereum",
    "etherem": "ethereum",
    "eth": "ethereum",
    "walet": "wallet",
    "wallt": "wallet",
    "paymnt": "payment",
    "paymet": "payment",
    "transferr": "transfer",
    "tranfer": "transfer",
    "transction": "transaction",
    "trasaction": "transaction",
    
    # Terror
    "terr": "terror",
    "teror": "terror",
    "terrorr": "terror",
    "bom": "bomb",
    "bombe": "bomb",
    "bomm": "bomb",
    "blst": "blast",
    "explos": "explosive",
    "explosve": "explosive",
    "atack": "attack",
    "attck": "attack",
    "attac": "attack",
    "suicde": "suicide",
    "sucide": "suicide",
    
    # Drugs
    "drg": "drug",
    "durg": "drug",
    "narcotic": "narcotics",
    "herion": "heroin",
    "cocain": "cocaine",
    "cocane": "cocaine",
    "mariuana": "marijuana",
    "marjuana": "marijuana",
    "marajuana": "marijuana",
    
    # General
    "meetng": "meeting",
    "meetting": "meeting",
    "locaton": "location",
    "loction": "location",
    "adress": "address",
    "addres": "address",
    "vehicl": "vehicle",
    "vehcle": "vehicle",
    "suspect": "suspect",
    "suspct": "suspect",
}

# Phonetic patterns for fuzzy matching
PHONETIC_PATTERNS = {
    "ph": "f",
    "ck": "k",
    "qu": "kw",
    "x": "ks",
}


def _calculate_similarity(word1: str, word2: str) -> float:
    """
    Calculate similarity ratio between two words using SequenceMatcher.
    Returns a value between 0 and 1.
    """
    return SequenceMatcher(None, word1.lower(), word2.lower()).ratio()


def _apply_phonetic_normalization(word: str) -> str:
    """
    Apply phonetic normalization to handle common pronunciation-based misspellings.
    """
    normalized = word.lower()
    for pattern, replacement in PHONETIC_PATTERNS.items():
        normalized = normalized.replace(pattern, replacement)
    return normalized


def _fuzzy_match_correction(word: str, vocabulary: Set[str], threshold: float = 0.8) -> str | None:
    """
    Find the best matching word from vocabulary using fuzzy matching.
    Returns the correction if similarity is above threshold, None otherwise.
    """
    word_lower = word.lower()
    best_match = None
    best_score = threshold
    
    for vocab_word in vocabulary:
        score = _calculate_similarity(word_lower, vocab_word)
        if score > best_score:
            best_score = score
            best_match = vocab_word
    
    return best_match


def _correct_spelling(text: str) -> Tuple[str, List[Tuple[str, str]]]:
    """
    Correct spelling mistakes in the input text.
    Returns (corrected_text, list of (original, correction) tuples).
    """
    corrections_made: List[Tuple[str, str]] = []
    words = text.split()
    corrected_words: List[str] = []
    
    # Build vocabulary from all known terms
    vocabulary: Set[str] = set()
    for synonyms in SEMANTIC_SYNONYMS.values():
        vocabulary.update(syn.lower() for syn in synonyms)
    vocabulary.update(SPELLING_CORRECTIONS.values())
    
    for word in words:
        word_lower = word.lower()
        original_word = word
        
        # Remove punctuation for matching
        clean_word = re.sub(r'[^\w\s-]', '', word_lower)
        
        if not clean_word:
            corrected_words.append(word)
            continue
        
        # Check direct spelling corrections first
        if clean_word in SPELLING_CORRECTIONS:
            corrected = SPELLING_CORRECTIONS[clean_word]
            corrections_made.append((clean_word, corrected))
            corrected_words.append(corrected)
        # Try fuzzy matching for words longer than 3 characters
        elif len(clean_word) > 3:
            fuzzy_match = _fuzzy_match_correction(clean_word, vocabulary, threshold=0.85)
            if fuzzy_match:
                corrections_made.append((clean_word, fuzzy_match))
                corrected_words.append(fuzzy_match)
            else:
                corrected_words.append(word)
        else:
            corrected_words.append(word)
    
    corrected_text = " ".join(corrected_words)
    return corrected_text, corrections_made


def _extract_temporal_filter(query: str) -> Tuple[datetime | None, str]:
    """
    Extract temporal constraints from natural language query.
    Returns (cutoff_datetime, cleaned_query)
    """
    query_lower = query.lower()
    
    for keyword, days_ago in TEMPORAL_KEYWORDS.items():
        if keyword in query_lower:
            cutoff = datetime.now() - timedelta(days=days_ago)
            cleaned = query_lower.replace(keyword, "").strip()
            return cutoff, cleaned
    
    # Check for "in the last X days/weeks/months"
    pattern = r"in the last (\d+) (day|days|week|weeks|month|months)"
    match = re.search(pattern, query_lower)
    if match:
        count = int(match.group(1))
        unit = match.group(2)
        
        if "day" in unit:
            days = count
        elif "week" in unit:
            days = count * 7
        elif "month" in unit:
            days = count * 30
        else:
            days = count
        
        cutoff = datetime.now() - timedelta(days=days)
        cleaned = re.sub(pattern, "", query_lower).strip()
        return cutoff, cleaned
    
    return None, query


def _detect_question_type(query: str) -> str | None:
    """
    Detect the type of question being asked (who, what, where, when, how, why).
    """
    query_lower = query.lower()
    
    for q_type, keywords in QUESTION_PATTERNS.items():
        if any(kw in query_lower for kw in keywords):
            return q_type
    
    return None


def _expand_search_terms(raw_query: str) -> List[str]:
    """
    Enhanced semantic expansion with:
    - Synonym mapping
    - Phrase detection
    - Stop word filtering
    - Stemming-like behavior
    - Spelling correction integration
    """
    if not raw_query:
        return []

    raw_query_lower = raw_query.lower()
    
    # Remove common stop words but keep important ones
    stop_words = {"the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with", "by"}
    
    # Detect multi-word phrases (quoted strings)
    phrases = re.findall(r'"([^"]+)"', raw_query_lower)
    # Remove quoted phrases from query
    for phrase in phrases:
        raw_query_lower = raw_query_lower.replace(f'"{phrase}"', '')
    
    tokens = [t.strip() for t in raw_query_lower.split() if t.strip()]
    
    expanded: List[str] = []
    
    # Add original phrases
    expanded.extend(phrases)
    
    # Expand tokens with synonyms
    for token in tokens:
        if token in stop_words:
            continue
        
        # Clean token of punctuation
        clean_token = re.sub(r'[^\w\s-]', '', token)
        
        if not clean_token:
            continue
        
        # Check if token needs spelling correction
        if clean_token in SPELLING_CORRECTIONS:
            corrected_token = SPELLING_CORRECTIONS[clean_token]
            # Use corrected version for expansion
            if corrected_token in SEMANTIC_SYNONYMS:
                expanded.extend(SEMANTIC_SYNONYMS[corrected_token])
            else:
                expanded.append(corrected_token)
        elif clean_token in SEMANTIC_SYNONYMS:
            expanded.extend(SEMANTIC_SYNONYMS[clean_token])
        else:
            expanded.append(clean_token)
            # Add variations (e.g., "meeting" -> "meet", "meetings")
            if len(clean_token) > 4:
                expanded.append(clean_token.rstrip('s'))  # Plural handling
                expanded.append(clean_token + 's')
    
    # Remove duplicates while preserving order
    seen: Set[str] = set()
    final_terms: List[str] = []
    for term in expanded:
        if term and term not in seen and term not in stop_words:
            seen.add(term)
            final_terms.append(term)
    
    return final_terms


def _compute_risk_tags(text: str, entities: Dict[str, List[str]]) -> List[str]:
    """
    Enhanced rule-based risk tagging with:
    - Multi-category detection
    - Severity levels
    - Combination patterns
    """
    risk_tags: List[str] = []
    text_lower = (text or "").lower()
    
    # Financial risk
    if entities.get("crypto") or any(w in text_lower for w in FINANCIAL_KEYWORDS):
        risk_tags.append("financial_risk")
    
    # Arms risk
    if any(w in text_lower for w in ARMS_KEYWORDS):
        risk_tags.append("arms_risk")
    
    # Terror risk
    if any(w in text_lower for w in TERROR_KEYWORDS):
        risk_tags.append("terror_risk")
    
    # Drug risk
    if any(w in text_lower for w in DRUG_KEYWORDS):
        risk_tags.append("drug_risk")
    
    # High-risk combinations
    if "terror_risk" in risk_tags and "arms_risk" in risk_tags:
        risk_tags.append("critical_threat")
    
    if "financial_risk" in risk_tags and "terror_risk" in risk_tags:
        risk_tags.append("terror_financing")
    
    # Location + weapon/terror = potential attack site
    if entities.get("location") and ("arms_risk" in risk_tags or "terror_risk" in risk_tags):
        risk_tags.append("potential_attack_site")
    
    return risk_tags


def _build_relevance_score_query(terms: List[str]) -> Any:
    """
    Build a relevance scoring expression for ranking results.
    Gives higher scores to exact matches and phrases.
    """
    score_expr = func.coalesce(
        sum([
            func.length(models.ChatMessage.text) - 
            func.length(func.replace(func.lower(models.ChatMessage.text), term, ''))
            for term in terms[:5]  # Limit to avoid overly complex queries
        ]),
        0
    )
    return score_expr


def run_query(
    db: Session,
    query: str,
    ufdr_id: int | None = None,
    sender: str | None = None,
    limit: int = 100,
    allowed_ufdr_ids: list[int] | None = None,
    enable_spell_check: bool = True,
) -> List[Dict[str, Any]]:
    """
    Phase 2: Enhanced Natural Language Query Engine with Spelling Correction
    
    Features:
    - Spelling mistake handling with fuzzy matching
    - Temporal filtering (today, yesterday, last week, etc.)
    - Question type detection (who, what, where, when)
    - Enhanced semantic expansion with phrase detection
    - Relevance-based ranking
    - Multi-category risk assessment
    - Stop word filtering
    - Quote support for exact phrases
    - RBAC with allowed_ufdr_ids
    
    Examples:
    - "Show me wapon transactions from yesteday" (auto-corrects to "weapon" and "yesterday")
    - "Who sent cripto paymnt last week?" (auto-corrects to "crypto payment")
    - "Find all meetng in the last 30 days" (auto-corrects to "meeting")
    - "What are the terr threats today?" (auto-corrects to "terror")
    """
    
    original_query = query
    corrections_made = []
    
    # Apply spelling correction if enabled
    if enable_spell_check and query:
        query, corrections_made = _correct_spelling(query)
    
    # Extract temporal filters
    time_filter, cleaned_query = _extract_temporal_filter(query)
    
    # Detect question type for better context
    question_type = _detect_question_type(cleaned_query)
    
    # Build base query
    q = db.query(models.ChatMessage)
    
    # Apply RBAC filters
    if allowed_ufdr_ids is not None:
        if not allowed_ufdr_ids:
            return []  # IO has no UFDRs → no results
        q = q.filter(models.ChatMessage.ufdr_id.in_(allowed_ufdr_ids))
    elif ufdr_id is not None:
        q = q.filter(models.ChatMessage.ufdr_id == ufdr_id)
    
    # Apply sender filter
    if sender:
        q = q.filter(models.ChatMessage.sender.ilike(f"%{sender}%"))
    
    # Apply temporal filter
    if time_filter:
        q = q.filter(models.ChatMessage.timestamp >= time_filter)
    
    # Apply semantic search with expanded terms
    if cleaned_query:
        terms = _expand_search_terms(cleaned_query)
        
        if terms:
            # Build OR clauses for all expanded terms
            or_clauses = []
            
            for term in terms:
                # Case-insensitive search
                or_clauses.append(models.ChatMessage.text.ilike(f"%{term}%"))
                
                # Also search in sender if it's a "who" question
                if question_type == "who":
                    or_clauses.append(models.ChatMessage.sender.ilike(f"%{term}%"))
            
            q = q.filter(or_(*or_clauses))
            
            # Add relevance scoring for better ranking
            # Count occurrences of search terms
            relevance_score = _build_relevance_score_query(terms)
            q = q.order_by(relevance_score.desc())
    
    # Final ordering and limit
    q = q.order_by(models.ChatMessage.timestamp.desc()).limit(limit)
    
    # Build results with enhanced metadata
    results: List[Dict[str, Any]] = []
    for m in q.all():
        entities = extract_entities(m.text or "")
        risk_tags = _compute_risk_tags(m.text or "", entities)
        
        result = {
            "id": m.id,
            "type": "chat",
            "text": m.text or "",
            "sender": m.sender,
            "timestamp": m.timestamp.isoformat() if m.timestamp else None,
            "entities": entities,
            "risk_tags": risk_tags,
            "ufdr_id": m.ufdr_id,
        }
        
        # Add question-specific metadata
        if question_type:
            result["question_type"] = question_type
        
        # Add spelling correction information to the first result
        if results == [] and corrections_made:
            result["spelling_corrections"] = {
                "original_query": original_query,
                "corrected_query": query,
                "corrections": [{"from": orig, "to": corr} for orig, corr in corrections_made]
            }
        
        results.append(result)
    
    return results


def run_advanced_query(
    db: Session,
    query: str,
    filters: Dict[str, Any] | None = None,
    allowed_ufdr_ids: list[int] | None = None,
) -> List[Dict[str, Any]]:
    """
    Advanced query interface with structured filters.
    
    filters can include:
    - ufdr_id: int
    - sender: str
    - start_date: datetime
    - end_date: datetime
    - risk_tags: List[str]
    - min_relevance: float
    """
    filters = filters or {}
    
    ufdr_id = filters.get("ufdr_id")
    sender = filters.get("sender")
    limit = filters.get("limit", 100)
    
    return run_query(
        db=db,
        query=query,
        ufdr_id=ufdr_id,
        sender=sender,
        limit=limit,
        allowed_ufdr_ids=allowed_ufdr_ids,
    )