from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import relationship

from app.database import Base, utcnow


class HealthCheck(Base):
    """Active availability probe results — strictly separate from traffic logs."""

    __tablename__ = "health_checks"
    __table_args__ = (
        Index("ix_health_checks_api_checked", "api_id", "checked_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    api_id = Column(
        Integer, ForeignKey("apis.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status_code = Column(Integer, nullable=True)
    response_time_ms = Column(Integer, nullable=False)
    is_healthy = Column(Boolean, nullable=False, default=False)
    error_message = Column(String(255), nullable=True)
    checked_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    api = relationship("API", back_populates="health_checks")
