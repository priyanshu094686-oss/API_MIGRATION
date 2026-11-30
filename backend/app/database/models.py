"""SQLAlchemy ORM models for MigrationIQ persistence."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import relationship

from app.database.db import Base


def utcnow():
    return datetime.now(timezone.utc)


class RepositoryRecord(Base):
    __tablename__ = "repositories"

    id = Column(String(64), primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    source_type = Column(String(32), nullable=False)  # zip | github | demo
    source_url = Column(String(512), nullable=True)
    original_path = Column(String(512), nullable=False)
    file_count = Column(Integer, default=0)
    python_file_count = Column(Integer, default=0)
    metadata_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    migrations = relationship("MigrationRecord", back_populates="repository", cascade="all, delete-orphan")


class ChangelogRecord(Base):
    __tablename__ = "changelogs"

    id = Column(String(64), primary_key=True, index=True)
    library = Column(String(128), nullable=False, default="unknown")
    old_version = Column(String(64), nullable=True)
    new_version = Column(String(64), nullable=True)
    raw_text = Column(Text, nullable=False)
    parsed_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class MigrationRecord(Base):
    __tablename__ = "migrations"

    id = Column(String(64), primary_key=True, index=True)
    repository_id = Column(String(64), ForeignKey("repositories.id"), nullable=False)
    changelog_id = Column(String(64), ForeignKey("changelogs.id"), nullable=True)
    library = Column(String(128), nullable=False, default="unknown")
    old_version = Column(String(64), nullable=True)
    new_version = Column(String(64), nullable=True)
    provider_used = Column(String(64), nullable=False, default="deterministic")
    model_used = Column(String(128), nullable=True)
    status = Column(String(32), nullable=False, default="pending")
    current_stage = Column(String(64), nullable=False, default="initialized")
    progress_percent = Column(Integer, default=0)
    workspace_path = Column(String(512), nullable=True)

    files_analysed = Column(Integer, default=0)
    deprecated_calls_detected = Column(Integer, default=0)
    confidence_score = Column(Float, default=0.0)
    confidence_label = Column(String(32), default="UNVERIFIED")
    confidence_breakdown = Column(JSON, default=dict)
    regression_status = Column(String(32), default="INCOMPLETE")

    plan_json = Column(JSON, default=list)
    patches_json = Column(JSON, default=list)
    baseline_tests_json = Column(JSON, default=dict)
    final_tests_json = Column(JSON, default=dict)
    correction_attempts_json = Column(JSON, default=list)
    regression_report_json = Column(JSON, default=dict)
    logs_json = Column(JSON, default=list)
    error_message = Column(Text, nullable=True)
    approved = Column(Boolean, default=False)
    rolled_back = Column(Boolean, default=False)

    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    repository = relationship("RepositoryRecord", back_populates="migrations")
    reports = relationship("ReportRecord", back_populates="migration", cascade="all, delete-orphan")


class ReportRecord(Base):
    __tablename__ = "reports"

    id = Column(String(64), primary_key=True, index=True)
    migration_id = Column(String(64), ForeignKey("migrations.id"), nullable=False)
    repository_name = Column(String(255), nullable=False)
    library = Column(String(128), nullable=False)
    markdown_content = Column(Text, nullable=False)
    markdown_path = Column(String(512), nullable=True)
    pdf_path = Column(String(512), nullable=True)
    summary_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    migration = relationship("MigrationRecord", back_populates="reports")


class SettingsRecord(Base):
    __tablename__ = "app_settings"

    key = Column(String(128), primary_key=True)
    value_json = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
