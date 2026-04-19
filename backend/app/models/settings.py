from sqlalchemy import Column, Integer, Boolean, Float, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Settings(Base):
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    email_notifications = Column(Boolean, default=True)
    slack_notifications = Column(Boolean, default=False)
    alerts_enabled = Column(Boolean, default=True)
    two_factor_auth = Column(Boolean, default=False)
    alert_threshold = Column(Float, default=70.0)

    user = relationship("User", back_populates="settings")
