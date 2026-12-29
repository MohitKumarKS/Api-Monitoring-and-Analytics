from sqlalchemy import Boolean, Column, Integer, String, DateTime, ForeignKey, Float, Index
from sqlalchemy.orm import relationship

from app.database import Base, utcnow


class Log(Base):
    __tablename__ = "logs"
    __table_args__ = (
        Index("ix_logs_api_ip_ts", "api_id", "ip_address", "timestamp"),
    )

    id = Column(Integer, primary_key=True, index=True)
    api_id = Column(
        Integer, ForeignKey("apis.id", ondelete="CASCADE"), nullable=False, index=True
    )
    api_key_id = Column(
        Integer, ForeignKey("api_keys.id", ondelete="SET NULL"), nullable=True, index=True
    )
    endpoint = Column(String, nullable=False)
    method = Column(String, nullable=False)
    status_code = Column(Integer, nullable=False, index=True)
    response_time = Column(Integer, nullable=False)  # milliseconds
    ip_address = Column(String, nullable=False, index=True)
    region = Column(String, nullable=False)
    risk_score = Column(Float, default=0.0, nullable=False)
    risk_reason = Column(String, nullable=True, default="Normal")
    is_simulated = Column(Boolean, default=False, nullable=False)
    source = Column(String(32), default="direct", nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    api = relationship("API", back_populates="logs")
