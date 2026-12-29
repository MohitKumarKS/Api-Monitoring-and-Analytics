from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Index
from sqlalchemy.orm import relationship

from app.database import Base, utcnow


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_user_status_created", "user_id", "status", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    api_id = Column(
        Integer, ForeignKey("apis.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ip_address = Column(String, nullable=True, index=True)
    type = Column(String, nullable=False)       # error | warning | info | success
    title = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String, nullable=False)   # critical | warning | resolved | info
    status = Column(String, default="active", nullable=False, index=True)  # active | resolved
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    user = relationship("User", back_populates="alerts")
    api = relationship("API", back_populates="alerts")
