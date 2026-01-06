from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    Text,
    ForeignKey,
    Index
)
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB ,TSVECTOR
from app.db.base import Base
from sqlalchemy.sql import func
from sqlalchemy.dialects import postgresql


# ... existing Base declaration etc.


# ==============================
# USERS
# ==============================
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    audit_logs = relationship("AuditLog", back_populates="user", cascade="all, delete-orphan")


# ==============================
# CASE
# ==============================
class Case(Base):
    __tablename__ = "cases"

    id = Column(Integer, primary_key=True, index=True)

    case_code = Column(String(50), unique=True, index=True, nullable=False)
    case_name = Column(String(255), nullable=False)

    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

    # ✅ REQUIRED FOR SQLALCHEMY
    ufdr_files = relationship("UFDRFile", back_populates="case")


# ==============================
# UFDR FILE
# ==============================
class UFDRFile(Base):
    __tablename__ = "ufdr_files"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id", ondelete="CASCADE"))
    filename = Column(String(255), nullable=False)
    original_name = Column(String(255), nullable=True)
    uploaded_by_id = Column(Integer, ForeignKey("users.id"))
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    # ✅ MUST MATCH Case.ufdr_files
    case = relationship("Case", back_populates="ufdr_files")

    chats = relationship("ChatMessage", back_populates="ufdr_file", cascade="all, delete-orphan")
    calls = relationship("CallLog", back_populates="ufdr_file", cascade="all, delete-orphan")
    contacts = relationship("Contact", back_populates="ufdr_file", cascade="all, delete-orphan")
    media_files = relationship("MediaFile", back_populates="ufdr_file", cascade="all, delete-orphan")
    intel = relationship("UFDRIntel", back_populates="ufdr_file", cascade="all, delete-orphan")


# ==============================
# CHAT MESSAGES
# ==============================
class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))

    sender = Column(Text)
    receiver = Column(Text)
    timestamp = Column(DateTime)
    text = Column(Text)
    platform = Column(Text)

    ufdr_file = relationship("UFDRFile", back_populates="chats")



# ==============================
# CALL LOGS
# ==============================
class CallLog(Base):
    __tablename__ = "call_logs"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))

    caller = Column(Text)         # extended for long names
    callee = Column(Text)         # extended for long names
    timestamp = Column(DateTime)
    duration_seconds = Column(Integer)
    call_type = Column(String(50))
    source = Column(Text)         # NEW

    # FIXED relationship
    ufdr_file = relationship("UFDRFile", back_populates="calls")



# ==============================
# CONTACTS
# ==============================
class Contact(Base):
    __tablename__ = "contacts"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))
    name = Column(String(255))
    phone = Column(String(50))
    email = Column(String(255))

    ufdr_file = relationship("UFDRFile", back_populates="contacts")


# ==============================
# MEDIA FILES
# ==============================
class MediaFile(Base):
    __tablename__ = "media_files"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))
    source_file = Column(String(255))
    file_type = Column(String(50))
    file_path = Column(String(255))
    size = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)

    ufdr_file = relationship("UFDRFile", back_populates="media_files")

# ==============================
# BROWSER HISTORY
# ==============================
class BrowserHistory(Base):
    __tablename__ = "browser_history"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))

    url = Column(Text)
    domain = Column(String(255))
    title = Column(Text)
    browser = Column(String(100))
    case_tag = Column(String(100))

    visit_time = Column(DateTime)

    visit_count = Column(Integer, nullable=True)   # <-- REQUIRED

    ufdr_file = relationship("UFDRFile")



# ==============================
# DOWNLOAD HISTORY
# ==============================
class DownloadHistory(Base):
    __tablename__ = "download_history"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))
    file_name = Column(Text)
    url = Column(Text)
    download_time = Column(DateTime)
    file_type = Column(String(50))

    ufdr_file = relationship("UFDRFile")


# ==============================
# LOCATION HISTORY
# ==============================
class LocationHistory(Base):
    __tablename__ = "location_history"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))

    latitude = Column(String(50))
    longitude = Column(String(50))
    timestamp = Column(DateTime)

    source = Column(String(100))     # GPS / WiFi / CellTower
    case_tag = Column(String(100))

    ufdr_file = relationship("UFDRFile")



# ==============================
# INTEL
# ==============================
class UFDRIntel(Base):
    __tablename__ = "ufdr_intel"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))
    intel_type = Column(String(50))
    intel_key = Column(String(255))
    intel_value = Column(Text)
    extra_info = Column(Text)   # <---- ADD THIS
    created_at = Column(DateTime, default=datetime.utcnow)

    ufdr_file = relationship("UFDRFile", back_populates="intel")



# ==============================
# AUDIT LOGS
# ==============================
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    action = Column(String(255))
    endpoint = Column(String(255))
    timestamp = Column(DateTime, default=datetime.utcnow)
    details = Column(Text)

    user = relationship("User", back_populates="audit_logs")




# ==============================
# EVIDENCE FLAGS (MATCHES YOUR DB)
# ==============================
class EvidenceFlag(Base):
    __tablename__ = "evidence_flags"

    id = Column(Integer, primary_key=True, index=True)

    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id"), nullable=False)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False)
    message_id = Column(Integer, nullable=True)

    evidence_type = Column(String, nullable=True)
    threat_level = Column(String, nullable=True)
    keyword = Column(String, nullable=True)
    context = Column(Text, nullable=True)
    content = Column(Text, nullable=True)

    severity = Column(String, default="LOW")
    detected_at = Column(DateTime, default=datetime.utcnow)


# ==============================
# LIVE ALERTS
# ==============================
class LiveAlert(Base):
    __tablename__ = "live_alerts"

    id = Column(Integer, primary_key=True)
    case_id = Column(Integer, ForeignKey("cases.id"))
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id"))
    alert_type = Column(String(100))
    message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


# ==============================
# CASE NOTES
# ==============================
class CaseNote(Base):
    __tablename__ = "case_notes"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id", ondelete="CASCADE"))
    user_id = Column(Integer, ForeignKey("users.id"))
    note = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


# ==============================
# NOTIFICATIONS
# ==============================
class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class AnalysisReport(Base):
    __tablename__ = "analysis_reports"

    id = Column(Integer, primary_key=True, index=True)

    case_id = Column(Integer, nullable=False)
    ufdr_id = Column(Integer, nullable=True)

    query_text = Column(Text, nullable=False)
    sql_raw = Column(Text, nullable=True)
    sql_final = Column(Text, nullable=True)

    # JSONB FIELDS (CRITICAL)
    result_rows = Column(JSONB, nullable=False, server_default="[]")
    selected_rows = Column(JSONB, nullable=False, server_default="[]")

    notes = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

try:
    from pgvector.sqlalchemy import Vector
    PGVECTOR_AVAILABLE = True
except:
    PGVECTOR_AVAILABLE = False


class TextArtifact(Base):
    __tablename__ = "text_artifacts"

    id = Column(Integer, primary_key=True, index=True)

    case_id = Column(Integer, index=True)
    ufdr_id = Column(Integer, index=True)

    artifact_type = Column(String(50), nullable=False)
    artifact_id = Column(Integer, nullable=True)

    text = Column(Text, nullable=False)

    phone_numbers = Column(JSONB, default=list)
    emails = Column(JSONB, default=list)
    urls = Column(JSONB, default=list)
    names = Column(JSONB, default=list)

    if PGVECTOR_AVAILABLE:
        embedding = Column(Vector(1536))
    else:
        embedding = Column(JSONB, default=list)

    tsv = Column(TSVECTOR)

    created_at = Column(DateTime, default=datetime.utcnow)

    # *** FIX ADDED HERE ***
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
    # **********************

    __table_args__ = (
        Index("ix_text_artifacts_case_ufdr", "case_id", "ufdr_id"),
        Index("ix_text_artifacts_tsv", "tsv", postgresql_using="gin"),
    )

class CrossCaseReport(Base):
    __tablename__ = "crosscase_reports"

    id = Column(Integer, primary_key=True, index=True)

    case_ids = Column(JSONB, nullable=False)     # list of case IDs
    summary = Column(Text, nullable=False)       # human readable summary
    raw_json = Column(JSONB, nullable=False)     # detailed JSON

    created_at = Column(DateTime(timezone=True), server_default=func.now())
 
class InstalledApplication(Base):
    __tablename__ = "installed_applications"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id"))
    uploaded_by_id = Column(Integer, ForeignKey("users.id"))
    filename = Column(String)

    app_id = Column(String)
    name = Column(String)
    version = Column(String)
    identifier = Column(String)
    purchase_date = Column(String)

    permissions = Column(Text)
    categories = Column(Text)
    directories = Column(Text)

    decoding_status = Column(String)
    is_emulatable = Column(String)
    operation_mode = Column(String)