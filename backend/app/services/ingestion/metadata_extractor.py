# backend/app/services/ingestion/metadata_extractor.py

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict


def normalize_timestamp(value: Any) -> datetime | None:
    """
    Try to convert a raw timestamp value from UFDR JSON into a datetime.
    Accepts:
    - ISO strings: "2025-11-21T10:35:00"
    - "YYYY-MM-DD HH:MM:SS"
    - Unix timestamp (int/float)
    Returns None if parsing fails.
    """
    if value is None:
        return None

    # If it's already a datetime, just return it
    if isinstance(value, datetime):
        return value

    # If it's numeric (unix timestamp)
    try:
        if isinstance(value, (int, float)):
            return datetime.utcfromtimestamp(value)
    except Exception:
        pass

    # If it's a string
    if isinstance(value, str):
        # Try ISO-8601 first
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except Exception:
            pass

        # Try common "YYYY-MM-DD HH:MM:SS" format
        for fmt in ("%Y-%m-%d %H:%M:%S", "%d-%m-%Y %H:%M:%S"):
            try:
                return datetime.strptime(value, fmt)
            except Exception:
                continue

    # If all fails
    return None


def extract_media_metadata_from_json(item: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract basic media metadata from a JSON item.
    Expected optional keys:
        - file_path
        - file_type
        - sender
        - receiver
        - timestamp
        - exif (dict or str)
        - gps_lat, gps_lng
    """
    file_path = item.get("file_path") or item.get("path") or "unknown_media"
    file_type = item.get("file_type") or item.get("type") or "unknown"
    sender = item.get("sender")
    receiver = item.get("receiver")
    ts_raw = item.get("timestamp")
    timestamp = normalize_timestamp(ts_raw)

    exif_data = None
    exif_raw = item.get("exif")
    if isinstance(exif_raw, dict):
        # store as stringified JSON
        import json

        exif_data = json.dumps(exif_raw)
    elif isinstance(exif_raw, str):
        exif_data = exif_raw

    gps_lat = item.get("gps_lat") or item.get("lat") or None
    gps_lng = item.get("gps_lng") or item.get("lng") or None

    return {
        "file_path": file_path,
        "file_type": file_type,
        "sender": sender,
        "receiver": receiver,
        "timestamp": timestamp,
        "exif_data": exif_data,
        "gps_lat": gps_lat,
        "gps_lng": gps_lng,
    }
