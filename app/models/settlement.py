from sqlalchemy import Column, Integer, ForeignKey, DateTime, Numeric, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Settlement(Base):
    __tablename__ = "settlements"

    id = Column(Integer, primary_key=True, index=True)
    group_id = Column(Integer, ForeignKey("groups.id"), nullable=False)
    payer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    payee_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    note = Column(String(255), nullable=True)
    # ── Concurrency Fix 1 (Settlements): Idempotency Key ────────────────────
    # Prevents the same settlement from being recorded twice on retry/double-click.
    idempotency_key = Column(String(64), nullable=True, unique=True, index=True)
    settled_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    payer = relationship("User", foreign_keys=[payer_id], back_populates="settlements_paid")
    payee = relationship("User", foreign_keys=[payee_id], back_populates="settlements_received")
