from sqlalchemy import Column, Integer, String, DateTime, Text
from datetime import datetime
from app.database import Base


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    type = Column(String, nullable=False)       # error | warning | info | success
    title = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String, nullable=False)   # critical | warning | resolved | info
    status = Column(String, default="active")   # active | resolved
    created_at = Column(DateTime, default=datetime.utcnow)
