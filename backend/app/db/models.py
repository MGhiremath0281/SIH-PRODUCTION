from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    Text,
    ForeignKey,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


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
    case_name = Column(String(255), nullable=False)
    case_code = Column(String(50), unique=True, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

    ufdr_files = relationship("UFDRFile", back_populates="case", cascade="all, delete-orphan")


# ==============================
# UFDR SESSION
# ==============================
class UFDRFile(Base):
    __tablename__ = "ufdr_files"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id", ondelete="CASCADE"))
    filename = Column(String(255), nullable=False)
    original_name = Column(String(255), nullable=True)
    uploaded_by_id = Column(Integer, ForeignKey("users.id"))
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    case = relationship("Case", back_populates="ufdr_files")

    # ✅ CORRECT RELATIONSHIP NAMES
    chats = relationship("ChatMessage", back_populates="ufdr_file", cascade="all, delete-orphan")
    calls = relationship("CallLog", back_populates="ufdr_file", cascade="all, delete-orphan")
    contacts = relationship("Contact", back_populates="ufdr_file", cascade="all, delete-orphan")
    media_files = relationship("MediaFile", back_populates="ufdr_file", cascade="all, delete-orphan")
    intel = relationship("UFDRIntel", back_populates="ufdr_file", cascade="all, delete-orphan")


# ==============================
# CHAT
# ==============================
class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))
    sender = Column(String(100))
    receiver = Column(String(100))
    timestamp = Column(DateTime)
    text = Column(Text)
    platform = Column(String(50))

    ufdr_file = relationship("UFDRFile", back_populates="chats")


# ==============================
# CALLS
# ==============================
class CallLog(Base):
    __tablename__ = "call_logs"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))
    caller = Column(String(50))
    callee = Column(String(50))
    timestamp = Column(DateTime)
    duration_seconds = Column(Integer)
    call_type = Column(String(50))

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
# MEDIA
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
# INTEL
# ==============================
class UFDRIntel(Base):
    __tablename__ = "ufdr_intel"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))
    intel_type = Column(String(50))
    intel_key = Column(String(255))
    intel_value = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    ufdr_file = relationship("UFDRFile", back_populates="intel")


# ==============================
# AUDIT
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

class Evidence(Base):
    __tablename__ = "evidence"

    id = Column(Integer, primary_key=True)
    case_id = Column(Integer, ForeignKey("cases.id", ondelete="CASCADE"))
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))

    source_type = Column(String(50))   # chat / call / media
    source_id = Column(Integer)

    keyword = Column(String(255))
    risk_level = Column(String(50))  # LOW / MEDIUM / HIGH / CRITICAL

    snippet = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

class EvidenceFlag(Base):
    __tablename__ = "evidence_flags"

    id = Column(Integer, primary_key=True, index=True)
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id", ondelete="CASCADE"))
    case_id = Column(Integer, ForeignKey("cases.id", ondelete="CASCADE"))
    message_id = Column(Integer, ForeignKey("chat_messages.id", ondelete="SET NULL"))

    keyword = Column(String(255), nullable=False)
    threat_level = Column(String(50), nullable=False)
    context = Column(Text)
    detected_at = Column(DateTime, default=datetime.utcnow)

class LiveAlert(Base):
    __tablename__ = "live_alerts"

    id = Column(Integer, primary_key=True)
    case_id = Column(Integer, ForeignKey("cases.id"))
    ufdr_id = Column(Integer, ForeignKey("ufdr_files.id"))
    alert_type = Column(String(100))
    message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
