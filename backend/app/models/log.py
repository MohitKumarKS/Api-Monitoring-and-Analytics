from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Float
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base


class Log(Base):
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True, index=True)
    api_id = Column(Integer, ForeignKey("apis.id"), nullable=False)
    endpoint = Column(String, nullable=False)
    method = Column(String, nullable=False)
    status_code = Column(Integer, nullable=False)
    response_time = Column(Integer, nullable=False)  # milliseconds
    ip_address = Column(String, nullable=False)
    region = Column(String, nullable=False)
    risk_score = Column(Float, default=0.0)
    risk_reason = Column(String, nullable=True, default="Normal")
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    api = relationship("API", back_populates="logs")
