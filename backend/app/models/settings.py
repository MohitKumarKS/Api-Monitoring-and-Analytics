from sqlalchemy import Column, Integer, Boolean, Float, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


class Settings(Base):
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    email_notifications = Column(Boolean, default=True, nullable=False)
    slack_notifications = Column(Boolean, default=False, nullable=False)
    alerts_enabled = Column(Boolean, default=True, nullable=False)
    two_factor_auth = Column(Boolean, default=False, nullable=False)
    alert_threshold = Column(Float, default=70.0, nullable=False)

    user = relationship("User", back_populates="settings")
