from sqlalchemy import Column, Float, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship

from app.database import Base, utcnow


class API(Base):
    __tablename__ = "apis"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    base_url = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    health_check_path = Column(String(255), default="/health", nullable=False)
    timeout_seconds = Column(Float, default=10.0, nullable=False)
    rate_limit_rpm = Column(Integer, default=120, nullable=False)
    created_by = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    owner = relationship("User", back_populates="apis")
    api_keys = relationship("APIKey", back_populates="api", cascade="all, delete-orphan")
    logs = relationship("Log", back_populates="api", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="api", passive_deletes=True)
    health_checks = relationship(
        "HealthCheck", back_populates="api", cascade="all, delete-orphan"
    )
