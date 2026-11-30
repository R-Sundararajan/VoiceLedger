from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class BrowserSession(Base):
    __tablename__ = "auth_sessions"
    id = Column(String, primary_key=True)
    business_id = Column(String, nullable=False)
    csrf = Column(String, nullable=False)
    expires_at = Column(Integer, nullable=False)


class Customer(Base):
    __tablename__ = "customers"
    id = Column(String, primary_key=True)
    business_id = Column(String, nullable=False, index=True)
    name = Column(String, nullable=False)
    normalized_name = Column(String, nullable=False, index=True)


class Job(Base):
    __tablename__ = "jobs"
    id = Column(String, primary_key=True)
    business_id = Column(String, nullable=False, index=True)
    customer_id = Column(String, ForeignKey("customers.id"), nullable=False)
    service = Column(String, nullable=False)
    completed_date = Column(String, nullable=False)


class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(String, primary_key=True)
    business_id = Column(String, nullable=False, index=True)
    job_id = Column(String, ForeignKey("jobs.id"), unique=True, nullable=False)
    billed_paise = Column(Integer, nullable=False)
    __table_args__ = (
        CheckConstraint("billed_paise>=0 AND billed_paise<=1000000000"),
        CheckConstraint("typeof(billed_paise)='integer'").ddl_if(dialect="sqlite"),
    )


class Expense(Base):
    __tablename__ = "expenses"
    id = Column(String, primary_key=True)
    business_id = Column(String, nullable=False)
    job_id = Column(String, ForeignKey("jobs.id"), nullable=False, unique=True)
    incurred_paise = Column(Integer, nullable=False)
    paid_paise = Column(Integer, nullable=True)
    __table_args__ = (
        CheckConstraint("incurred_paise>=0"),
        CheckConstraint(
            "paid_paise IS NULL OR (paid_paise>=0 AND paid_paise<=incurred_paise)"
        ),
        CheckConstraint("typeof(incurred_paise)='integer'").ddl_if(dialect="sqlite"),
        CheckConstraint("paid_paise IS NULL OR typeof(paid_paise)='integer'").ddl_if(
            dialect="sqlite"
        ),
    )


class Payment(Base):
    __tablename__ = "payments"
    id = Column(String, primary_key=True)
    business_id = Column(String, nullable=False, index=True)
    invoice_id = Column(String, ForeignKey("invoices.id"), nullable=False)
    amount_paise = Column(Integer, nullable=False)
    method = Column(String, nullable=False)
    recorded_at = Column(Integer, nullable=False)
    __table_args__ = (
        CheckConstraint("amount_paise>0"),
        CheckConstraint("typeof(amount_paise)='integer'").ddl_if(dialect="sqlite"),
    )


class Reminder(Base):
    __tablename__ = "reminders"
    invoice_id = Column(String, ForeignKey("invoices.id"), primary_key=True)
    business_id = Column(String, nullable=False)
    due_date = Column(String, nullable=False)
    state = Column(String, nullable=False)


class Draft(Base):
    __tablename__ = "drafts"
    id = Column(String, primary_key=True)
    business_id = Column(String, nullable=False, index=True)
    session_id = Column(String, nullable=False, index=True)
    version = Column(Integer, nullable=False)
    state = Column(String, nullable=False)
    data = Column(JSON, nullable=False)
    summary_token = Column(String, nullable=True)
    summary_expires = Column(Integer, nullable=True)
    created_at = Column(Integer, nullable=False)


class Operation(Base):
    __tablename__ = "operations"
    id = Column(String, primary_key=True)
    business_id = Column(String, nullable=False)
    draft_id = Column(String, ForeignKey("drafts.id"), unique=True, nullable=False)
    key = Column(String, nullable=False)
    digest = Column(String, nullable=False)
    result = Column(JSON, nullable=False)
    __table_args__ = (UniqueConstraint("business_id", "key"),)


class Turn(Base):
    __tablename__ = "turns"
    id = Column(String, primary_key=True)
    business_id = Column(String, nullable=False)
    session_id = Column(String, nullable=False)
    turn_id = Column(String, nullable=False)
    digest = Column(String, nullable=False)
    result = Column(JSON, nullable=False)
    created_at = Column(Integer, nullable=False)
    __table_args__ = (UniqueConstraint("session_id", "turn_id"),)


class Audit(Base):
    __tablename__ = "audit_events"
    id = Column(String, primary_key=True)
    business_id = Column(String, nullable=False)
    operation_id = Column(String, ForeignKey("operations.id"), nullable=False)
    event = Column(String, nullable=False)
    recorded_at = Column(Integer, nullable=False)
