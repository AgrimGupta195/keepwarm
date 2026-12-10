import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _new_uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_new_uuid
    )
    clerk_user_id: Mapped[str | None] = mapped_column(Text, unique=True, nullable=True)
    email: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    monitors: Mapped[list["Monitor"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    alert_channels: Mapped[list["AlertChannel"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    api_keys: Mapped[list["ApiKey"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Monitor(Base):
    __tablename__ = "monitors"
    __table_args__ = (
        CheckConstraint("method IN ('GET','HEAD')", name="monitors_method_check"),
        CheckConstraint("interval_seconds >= 60", name="monitors_interval_check"),
        CheckConstraint(
            "timeout_seconds BETWEEN 1 AND 60", name="monitors_timeout_check"
        ),
        CheckConstraint(
            "state IN ('pending','up','failing','down','paused')",
            name="monitors_state_check",
        ),
        Index(
            "monitors_due_idx",
            "next_check_at",
            postgresql_where=text("state <> 'paused'"),
        ),
        Index("monitors_user_idx", "user_id"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_new_uuid
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    method: Mapped[str] = mapped_column(Text, nullable=False, server_default="GET")
    interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="15"
    )
    expected_status_min: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="200"
    )
    expected_status_max: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="299"
    )
    failure_threshold: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="2"
    )
    slow_threshold_ms: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="3000"
    )
    encrypted_headers: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    state: Mapped[str] = mapped_column(
        Text, nullable=False, server_default="pending"
    )
    consecutive_failures: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    next_check_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    public_slug: Mapped[str | None] = mapped_column(Text, unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="monitors")
    incidents: Mapped[list["Incident"]] = relationship(
        back_populates="monitor", cascade="all, delete-orphan"
    )
    alert_channels: Mapped[list["AlertChannel"]] = relationship(
        secondary="monitor_alert_channels", back_populates="monitors"
    )


class Check(Base):
    __tablename__ = "checks"
    __table_args__ = (
        Index("checks_monitor_time_idx", "monitor_id", text("checked_at DESC")),
        {"postgresql_partition_by": "RANGE (checked_at)"},
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_new_uuid
    )
    monitor_id: Mapped[str] = mapped_column(String(36), nullable=False)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        primary_key=True,
        server_default=func.now(),
        nullable=False,
    )
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_slow: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        Index(
            "one_open_incident_per_monitor",
            "monitor_id",
            unique=True,
            postgresql_where=text("resolved_at IS NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_new_uuid
    )
    monitor_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("monitors.id", ondelete="CASCADE"), nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cause: Mapped[str | None] = mapped_column(Text, nullable=True)

    monitor: Mapped["Monitor"] = relationship(back_populates="incidents")
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )


class AlertChannel(Base):
    __tablename__ = "alert_channels"
    __table_args__ = (
        CheckConstraint("kind IN ('telegram','email')", name="alert_channels_kind_check"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_new_uuid
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    target: Mapped[str] = mapped_column(Text, nullable=False)
    verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    verification_code: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="alert_channels")
    monitors: Mapped[list["Monitor"]] = relationship(
        secondary="monitor_alert_channels", back_populates="alert_channels"
    )
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="channel", cascade="all, delete-orphan"
    )


class MonitorAlertChannel(Base):
    __tablename__ = "monitor_alert_channels"

    monitor_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("monitors.id", ondelete="CASCADE"), primary_key=True
    )
    channel_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("alert_channels.id", ondelete="CASCADE"), primary_key=True
    )


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(
            "event IN ('down','recovered')", name="notifications_event_check"
        ),
        CheckConstraint(
            "status IN ('pending','sent','failed')", name="notifications_status_check"
        ),
        UniqueConstraint(
            "incident_id", "channel_id", "event", name="notifications_unique_event"
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_new_uuid
    )
    incident_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=True
    )
    channel_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("alert_channels.id", ondelete="CASCADE"), nullable=False
    )
    event: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default="pending"
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    next_try_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    incident: Mapped["Incident | None"] = relationship(back_populates="notifications")
    channel: Mapped["AlertChannel"] = relationship(back_populates="notifications")


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=_new_uuid
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    prefix: Mapped[str] = mapped_column(Text, nullable=False)
    key_hash: Mapped[bytes] = mapped_column(LargeBinary, unique=True, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="api_keys")
