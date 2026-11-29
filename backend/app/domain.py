from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import json
import secrets
import time
from uuid import uuid4
from sqlalchemy import select, func
from .database import Database
from .models import (
    Customer,
    Job,
    Invoice,
    Expense,
    Payment,
    Reminder,
    Draft,
    Operation,
    Turn,
    Audit,
)
from .normalization import (
    InvalidFact,
    collection_date,
    copied,
    money,
    normalized,
    payment_method,
    positive_confirmation,
)
from .schemas import Proposal, TurnRequest
from .evidence import (
    explicit_clear,
    material_payment_asserted,
    material_payment_denied,
    material_payment_only,
    unique_receipt_method,
)


def uid():
    return str(uuid4())


class DomainError(Exception):
    def __init__(self, message: str, code="invalid_fact", status=422):
        self.message, self.code, self.status = message, code, status


def totals(data: dict):
    billed, received, incurred, paid = (
        data.get(k)
        for k in (
            "billed_paise",
            "received_paise",
            "material_paise",
            "material_paid_paise",
        )
    )
    return {
        "outstanding_paise": (
            data.get("invoice_due_paise", 0) - received
            if data.get("kind") == "payment" and received is not None
            else billed - received
            if billed is not None and received is not None
            else None
        ),
        "margin_paise": billed - incurred
        if billed is not None and incurred is not None
        else None,
        "net_cash_paise": received - paid
        if received is not None and paid is not None
        else None,
    }


def rupees(paise):
    return (
        f"₹{paise / 100:,.2f}".removesuffix(".00")
        if paise is not None
        else "not yet known"
    )


class Ledger:
    def __init__(self, db: Database, clock=lambda: int(time.time())):
        self.db, self.clock = db, clock

    def active(self, session, business, sid):
        return session.scalar(
            select(Draft)
            .where(
                Draft.business_id == business,
                Draft.session_id == sid,
                Draft.state.in_(["collecting", "clarifying", "awaiting_confirmation"]),
            )
            .order_by(Draft.created_at.desc())
        )

    def snapshot(self, draft):
        if draft is None:
            return None
        return {
            "id": draft.id,
            "version": draft.version,
            "state": draft.state,
            "data": draft.data,
            "totals": totals(draft.data),
            "summary_token": draft.summary_token,
        }

    def invoices(self, session, business, include_settled=False):
        rows = session.execute(
            select(Invoice, Job, Customer)
            .join(Job, Invoice.job_id == Job.id)
            .join(Customer, Job.customer_id == Customer.id)
            .where(
                Invoice.business_id == business,
                Job.business_id == business,
                Customer.business_id == business,
            )
            .order_by(Job.completed_date.desc())
        ).all()
        result = []
        for invoice, job, customer in rows:
            received = session.scalar(
                select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                    Payment.invoice_id == invoice.id, Payment.business_id == business
                )
            )
            reminder = session.get(Reminder, invoice.id)
            expense = session.scalar(
                select(Expense).where(
                    Expense.job_id == job.id, Expense.business_id == business
                )
            )
            data = {
                "invoice_id": invoice.id,
                "job_id": job.id,
                "customer_id": customer.id,
                "customer": customer.name,
                "service": job.service,
                "completed_date": job.completed_date,
                "billed_paise": invoice.billed_paise,
                "received_paise": received,
                "outstanding_paise": invoice.billed_paise - received,
                "material_paise": expense.incurred_paise if expense else None,
                "material_paid_paise": expense.paid_paise if expense else None,
                "collection_date": reminder.due_date if reminder else None,
                "reminder_state": reminder.state if reminder else None,
            }
            data.update(totals(data))
            if include_settled or data["outstanding_paise"] > 0:
                result.append(data)
        return result

    def state(self, business, sid):
        with self.db.session() as session:
            return {
                "draft": self.snapshot(self.active(session, business, sid)),
                "records": self.invoices(session, business, True),
                "dues": self.invoices(session, business),
            }

    def context(self, business, sid):
        state = self.state(business, sid)
        candidates = [
            {key: row[key] for key in ("customer", "service", "outstanding_paise")}
            for row in state["dues"][:5]
        ]
        safe_draft = (
            {key: state["draft"][key] for key in ("version", "state", "data")}
            if state["draft"]
            else None
        )
        data = safe_draft["data"] if safe_draft else {}
        pending = (
            "received"
            if data
            and data.get("billed_paise") is not None
            and data.get("received_paise") is None
            else None
        )
        return {
            "draft": safe_draft,
            "pending_slot": pending,
            "outstanding_invoices": candidates,
            "reference_date": datetime.fromtimestamp(
                self.clock(), ZoneInfo("Asia/Kolkata")
            )
            .date()
            .isoformat(),
        }

    def replay(self, business, sid, request):
        digest = self.turn_digest(request)
        with self.db.session() as session:
            turn = session.scalar(
                select(Turn).where(
                    Turn.business_id == business,
                    Turn.session_id == sid,
                    Turn.turn_id == request.turn_id,
                )
            )
            if turn:
                if turn.digest != digest:
                    raise DomainError(
                        "This request identifier was already used for different input.",
                        "idempotency_conflict",
                        409,
                    )
                return turn.result

    @staticmethod
    def turn_digest(request):
        return hashlib.sha256(request.model_dump_json().encode()).hexdigest()

    def apply(self, business: str, sid: str, request: TurnRequest, proposal: Proposal):
        reference = datetime.fromtimestamp(
            self.clock(), ZoneInfo("Asia/Kolkata")
        ).date()
        with self.db.session(write=True) as session:
            prior = session.scalar(
                select(Turn).where(
                    Turn.session_id == sid,
                    Turn.turn_id == request.turn_id,
                    Turn.business_id == business,
                )
            )
            if prior:
                if prior.digest != self.turn_digest(request):
                    raise DomainError(
                        "Request identity conflict.", "idempotency_conflict", 409
                    )
                return prior.result
            draft = self.active(session, business, sid)
            if request.expected_version != (draft.version if draft else 0):
                raise DomainError(
                    "The card changed. Review the latest information before continuing.",
                    "stale_draft",
                    409,
                )
            language = request.language
            result = {
                "draft": None,
                "operation": None,
                "dues": None,
                "response_text": "",
                "response_kind": "clarification",
                "language": language,
            }
            if proposal.intent == "query_dues":
                dues = self.invoices(session, business)
                result["dues"] = dues
                result["response_text"] = self.dues_text(dues, language)
                result["response_kind"] = "dues"
            elif proposal.intent == "cancel":
                if draft:
                    draft.state, draft.summary_token = "cancelled", None
                    draft.version += 1
                result["response_text"] = (
                    "ரத்து செய்துவிட்டேன். புதிய வேலையைச் சொல்லலாம்."
                    if language == "ta-IN"
                    else "Cancelled. You can start another job."
                )
                result["response_kind"] = "cancelled"
            elif proposal.intent == "confirm":
                if (
                    not draft
                    or not positive_confirmation(request.text)
                    or proposal.changes
                ):
                    result["response_text"] = (
                        "Please review the current card and clearly confirm when ready."
                    )
                else:
                    result["operation"] = self._commit(
                        session,
                        business,
                        sid,
                        draft,
                        draft.version,
                        request.summary_token,
                        request.turn_id,
                    )
                    result["draft"] = self.snapshot(draft)
                    result["response_text"] = (
                        "சேமித்துவிட்டேன். வேறு என்ன பதிவு செய்ய வேண்டும்?"
                        if language == "ta-IN"
                        else "Saved. What would you like to record next?"
                    )
                    result["response_kind"] = "saved"
            elif proposal.intent == "unknown":
                result["response_text"] = (
                    "செய்த வேலை, கட்டணம் அல்லது வந்த பணத்தைச் சொல்லுங்கள்."
                    if language == "ta-IN"
                    else "Tell me about completed work, a payment, or who owes you money."
                )
            else:
                if not draft:
                    if proposal.intent in ("repeat", "select", "update_draft"):
                        raise DomainError(
                            "There is no active card. Describe a job or a payment first."
                        )
                    draft = Draft(
                        id=uid(),
                        business_id=business,
                        session_id=sid,
                        version=0,
                        state="collecting",
                        created_at=self.clock(),
                        data={
                            "kind": "payment"
                            if proposal.intent == "record_payment"
                            else "job",
                            "completed_date": reference.isoformat(),
                        },
                    )
                    session.add(draft)
                elif (
                    proposal.intent == "record_payment" and draft.data["kind"] == "job"
                ):
                    mentions = [
                        c.value
                        for c in proposal.changes
                        if c.field == "customer" and c.value
                    ]
                    same_customer = not mentions or all(
                        normalized(name) == normalized(draft.data.get("customer", ""))
                        for name in mentions
                    )
                    if (
                        draft.data.get("received_paise") is not None
                        or not same_customer
                    ):
                        raise DomainError(
                            "Finish or cancel this card before recording a separate payment."
                        )
                    # An answer to the active job's missing-receipt question belongs
                    # to that draft even if the interpreter labels it a payment.
                elif proposal.intent == "new_job" and draft.version > 0:
                    raise DomainError(
                        "Finish or cancel the current card before starting another job."
                    )
                data = dict(draft.data)
                errors = []
                for change in proposal.changes:
                    if (
                        change.field == "material_paid"
                        and material_payment_denied(request.text)
                        and change.value
                        not in (
                            None,
                            "unpaid",
                            "not paid",
                            "செலுத்தவில்லை",
                            "0",
                            "zero",
                            "பூஜ்ஜியம்",
                        )
                    ):
                        raise DomainError(
                            "You said the materials are unpaid. Please clarify their payment status."
                        )
                    if change.value is None and not explicit_clear(
                        change.field, request.text
                    ):
                        raise DomainError(
                            "Please explicitly name the field you want to clear.",
                            "invalid_interpretation",
                        )
                    if change.field in ("received", "method") and material_payment_only(
                        request.text
                    ):
                        continue
                    if (
                        change.field == "material_paid"
                        and not material_payment_asserted(request.text)
                    ):
                        continue
                    if normalized(change.evidence) not in normalized(request.text):
                        raise DomainError(
                            "The interpretation contained unsupported facts. Please say it again.",
                            "invalid_interpretation",
                        )
                    if change.value is not None and not copied(
                        change.value, change.evidence, request.text
                    ):
                        raise DomainError(
                            "The interpretation changed the spoken value. Please clarify.",
                            "invalid_interpretation",
                        )
                    try:
                        self.patch(data, change.field, change.value, reference)
                    except InvalidFact as exc:
                        errors.append(str(exc))
                if any(
                    change.field == "received" for change in proposal.changes
                ) and not data.get("method"):
                    method = unique_receipt_method(request.text)
                    if method:
                        data["method"] = method
                self.validate_values(data)
                question = (
                    (
                        "தொகை தெளிவாக இல்லை. ரூபாயையும் பைசாவையும் தனியாக மீண்டும் சொல்லுங்கள்."
                        if language == "ta-IN"
                        and any(
                            word in errors[0].lower()
                            for word in ("amount", "rupee", "paise", "decimal")
                        )
                        else errors[0]
                    )
                    if errors
                    else self.next_question(session, business, data, language)
                )
                draft.version += 1
                draft.data = data
                draft.summary_token, draft.summary_expires = None, None
                if question:
                    draft.state = "clarifying"
                    result["response_text"] = question
                else:
                    draft.state = "awaiting_confirmation"
                    draft.summary_token, draft.summary_expires = (
                        secrets.token_urlsafe(32),
                        self.clock() + 300,
                    )
                    result["response_text"] = self.summary(data, language)
                    result["response_kind"] = "summary"
                result["draft"] = self.snapshot(draft)
            if result["draft"] is None and draft and draft.state not in ("cancelled",):
                result["draft"] = self.snapshot(draft)
            session.add(
                Turn(
                    id=uid(),
                    business_id=business,
                    session_id=sid,
                    turn_id=request.turn_id,
                    digest=self.turn_digest(request),
                    result=result,
                    created_at=self.clock(),
                )
            )
            return result

    def patch(self, data, field, value, reference):
        mapping = {
            "customer": "customer",
            "service": "service",
            "billed": "billed_paise",
            "material": "material_paise",
            "material_paid": "material_paid_paise",
            "received": "received_paise",
            "method": "method",
            "collection_date": "collection_date",
        }
        if data["kind"] == "payment" and field in (
            "billed",
            "material",
            "material_paid",
            "service",
        ):
            raise InvalidFact(
                "A payment updates an existing invoice; finish it before describing another job."
            )
        if field == "choice":
            choices = data.get("choices", [])
            words = normalized(value or "")
            index = {
                "first": 0,
                "one": 0,
                "1": 0,
                "முதல்": 0,
                "second": 1,
                "two": 1,
                "2": 1,
                "இரண்டாவது": 1,
                "third": 2,
                "மூன்றாவது": 2,
            }.get(words)
            if words.isdecimal():
                index = int(words) - 1
            if index is None or index < 0 or index >= len(choices):
                raise InvalidFact("Please choose a displayed number.")
            selected = choices[index]
            data[
                "customer_id" if data.get("choice_kind") == "customer" else "invoice_id"
            ] = selected["id"]
            data.pop("choices", None)
            return
        key = mapping[field]
        if value is None:
            data.pop(key, None)
        elif field in ("billed", "material", "received"):
            data[key] = money(value)
        elif field == "material_paid":
            data[key] = (
                0
                if normalized(value) in ("unpaid", "not paid", "செலுத்தவில்லை")
                else (
                    money(value)
                    if normalized(value)
                    not in ("paid", "already paid", "செலுத்திவிட்டேன்")
                    else data.get("material_paise")
                )
            )
            if data[key] is None:
                raise InvalidFact("How much did you pay for materials?")
        elif field == "method":
            data[key] = payment_method(value)
        elif field == "collection_date":
            data[key] = collection_date(value, reference)
        else:
            data[key] = value.strip()
            if field == "service":
                data["service_original"] = value.strip()
                if any(word in normalized(value) for word in ("wiring", "வயரிங்")):
                    data[key] = "Electrical wiring"
            if field == "customer":
                for candidate in (
                    "customer_id",
                    "invoice_id",
                    "choices",
                    "choice_kind",
                ):
                    data.pop(candidate, None)

    @staticmethod
    def validate_values(data):
        billed, received, incurred, paid = (
            data.get(k)
            for k in (
                "billed_paise",
                "received_paise",
                "material_paise",
                "material_paid_paise",
            )
        )
        if billed is not None and received is not None and received > billed:
            raise DomainError(
                "The receipt exceeds the bill. Please clarify the amounts."
            )
        if paid is not None and incurred is not None and paid > incurred:
            raise DomainError(
                "Paid material cost exceeds the incurred cost. Please clarify it."
            )

    def next_question(self, session, business, data, language):
        tamil = language == "ta-IN"
        if not data.get("customer"):
            return "வாடிக்கையாளர் பெயர் என்ன?" if tamil else "What is the customer's name?"
        if data["kind"] == "job":
            if not data.get("service"):
                return "என்ன வேலை முடித்தீர்கள்?" if tamil else "What work did you complete?"
            if data.get("billed_paise") is None:
                return "மொத்த கட்டணம் எவ்வளவு?" if tamil else "What is the total bill?"
            matches = session.scalars(
                select(Customer).where(
                    Customer.business_id == business,
                    Customer.normalized_name == normalized(data["customer"]),
                )
            ).all()
            if len(matches) > 1 and not data.get("customer_id"):
                data["choices"] = [
                    {"id": c.id, "label": f"{c.name} · {c.id[:6]}"} for c in matches
                ]
                data["choice_kind"] = "customer"
                return "More than one customer has that name. Choose the displayed customer number."
            if len(matches) == 1:
                data["customer_id"] = matches[0].id
        else:
            invoices = [
                i
                for i in self.invoices(session, business)
                if normalized(i["customer"]) == normalized(data["customer"])
            ]
            if data.get("invoice_id"):
                invoices = [
                    i for i in invoices if i["invoice_id"] == data["invoice_id"]
                ]
            if not invoices:
                return "I couldn't find an outstanding invoice for that customer. Please clarify the name."
            if len(invoices) > 1:
                data["choices"] = [
                    {
                        "id": i["invoice_id"],
                        "label": f"{i['customer']} · {i['service']} · {rupees(i['outstanding_paise'])}",
                    }
                    for i in invoices
                ]
                data["choice_kind"] = "invoice"
                return "Which job is this payment for? Choose the displayed invoice number."
            data["invoice_id"], data["invoice_due_paise"] = (
                invoices[0]["invoice_id"],
                invoices[0]["outstanding_paise"],
            )
            if (
                data.get("received_paise") is not None
                and data["received_paise"] > data["invoice_due_paise"]
            ):
                raise DomainError("That payment exceeds the outstanding amount.")
        if data.get("received_paise") is None:
            return (
                "எவ்வளவு பணம் வந்தது? இன்னும் வரவில்லை என்றாலும் சொல்லுங்கள்."
                if tamil
                else "How much did the customer pay? Say if nothing has been paid yet."
            )
        if data["kind"] == "payment" and data["received_paise"] <= 0:
            return "Please say the amount received for this invoice."
        if data["received_paise"] > 0 and not data.get("method"):
            return (
                "பணம் ரொக்கமா, UPI வழியாகவா வந்தது?"
                if tamil
                else "Was it paid in cash, UPI or bank transfer?"
            )
        data.pop("choices", None)
        return None

    def summary(self, data, language):
        received = rupees(data.get("received_paise"))
        if data["kind"] == "payment":
            return (
                f"{data['customer']}: {received} via {data['method']} for the selected invoice. Confirm to record this payment."
                if language != "ta-IN"
                else f"{data['customer']}. {received} {data['method']} பணம் வந்தது. இந்த ரசீதைச் சேமிக்கலாமா?"
            )
        cost = rupees(data.get("material_paise"))
        paid_cost = rupees(data.get("material_paid_paise"))
        due = rupees(totals(data)["outstanding_paise"])
        date_text = data.get("collection_date") or (
            "தேதி தெரியவில்லை" if language == "ta-IN" else "date not yet known"
        )
        if language == "ta-IN":
            paid_note = (
                f" பொருளுக்கு கொடுத்தது {paid_cost}."
                if data.get("material_paid_paise") is not None
                else ""
            )
            return f"{data['customer']}. {data['service']}. கட்டணம் {rupees(data['billed_paise'])}. வந்தது {received}. பொருள் செலவு {cost}.{paid_note} பாக்கி {due}. {date_text}. சேமிக்கலாமா?"
        paid_note = (
            f"; materials paid {paid_cost}"
            if data.get("material_paid_paise") is not None
            else ""
        )
        return f"{data['customer']}, {data['service']}. Bill {rupees(data['billed_paise'])}; received {received}; material cost {cost}{paid_note}; due {due}, {date_text}. Confirm to save."

    @staticmethod
    def dues_text(dues, language):
        if not dues:
            return (
                "யாரிடமும் பாக்கி இல்லை."
                if language == "ta-IN"
                else "There are no outstanding payments."
            )
        rows = "; ".join(
            f"{r['customer']}: {rupees(r['outstanding_paise'])}" for r in dues[:5]
        )
        return (
            "வரவேண்டிய பணம்: " if language == "ta-IN" else "Outstanding payments: "
        ) + rows

    def confirm(self, business, sid, draft_id, request):
        with self.db.session(write=True) as session:
            draft = session.scalar(
                select(Draft).where(
                    Draft.id == draft_id,
                    Draft.business_id == business,
                    Draft.session_id == sid,
                )
            )
            if not draft:
                raise DomainError("Card not found.", "not_found", 404)
            return self._commit(
                session,
                business,
                sid,
                draft,
                request.expected_version,
                request.summary_token,
                request.idempotency_key,
            )

    def _commit(self, session, business, sid, draft, version, token, key):
        digest = hashlib.sha256(
            json.dumps([draft.id, version, token]).encode()
        ).hexdigest()
        prior = session.scalar(
            select(Operation).where(
                Operation.business_id == business, Operation.key == key
            )
        )
        if prior:
            if prior.digest != digest:
                raise DomainError(
                    "This confirmation key was used for another summary.",
                    "idempotency_conflict",
                    409,
                )
            return prior.result
        if (
            draft.state != "awaiting_confirmation"
            or draft.version != version
            or not token
            or not secrets.compare_digest(token, draft.summary_token or "")
            or (draft.summary_expires or 0) < self.clock()
        ):
            raise DomainError(
                "Please review and confirm the latest summary.",
                "stale_confirmation",
                409,
            )
        data = draft.data
        self.validate_values(data)
        if data["kind"] == "job":
            customer = (
                session.scalar(
                    select(Customer).where(
                        Customer.id == data.get("customer_id"),
                        Customer.business_id == business,
                    )
                )
                if data.get("customer_id")
                else None
            )
            if data.get("customer_id") and not customer:
                raise DomainError("The selected customer is unavailable.")
            if customer is None:
                existing = session.scalar(
                    select(Customer).where(
                        Customer.business_id == business,
                        Customer.normalized_name == normalized(data["customer"]),
                    )
                )
                if existing:
                    raise DomainError(
                        "A customer with that name was saved while you reviewed. Repeat the summary to resolve the customer again.",
                        "customer_changed",
                        409,
                    )
                customer = Customer(
                    id=uid(),
                    business_id=business,
                    name=data["customer"],
                    normalized_name=normalized(data["customer"]),
                )
                session.add(customer)
                session.flush()
            job = Job(
                id=uid(),
                business_id=business,
                customer_id=customer.id,
                service=data["service"],
                completed_date=data["completed_date"],
            )
            session.add(job)
            session.flush()
            invoice = Invoice(
                id=uid(),
                business_id=business,
                job_id=job.id,
                billed_paise=data["billed_paise"],
            )
            session.add(invoice)
            session.flush()
            if data.get("material_paise") is not None:
                session.add(
                    Expense(
                        id=uid(),
                        business_id=business,
                        job_id=job.id,
                        incurred_paise=data["material_paise"],
                        paid_paise=data.get("material_paid_paise"),
                    )
                )
            if (
                data.get("collection_date")
                and data["billed_paise"] > data["received_paise"]
            ):
                session.add(
                    Reminder(
                        invoice_id=invoice.id,
                        business_id=business,
                        due_date=data["collection_date"],
                        state="pending",
                    )
                )
        else:
            invoice = session.scalar(
                select(Invoice).where(
                    Invoice.id == data.get("invoice_id"),
                    Invoice.business_id == business,
                )
            )
            if not invoice:
                raise DomainError("Invoice not found.", "not_found", 404)
        received = session.scalar(
            select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                Payment.invoice_id == invoice.id, Payment.business_id == business
            )
        )
        if data["received_paise"] > invoice.billed_paise - received:
            raise DomainError(
                "This invoice's balance changed. Review it again.",
                "balance_conflict",
                409,
            )
        payment_id = None
        if data["received_paise"] > 0:
            payment_id = uid()
            session.add(
                Payment(
                    id=payment_id,
                    business_id=business,
                    invoice_id=invoice.id,
                    amount_paise=data["received_paise"],
                    method=data["method"],
                    recorded_at=self.clock(),
                )
            )
        remaining = invoice.billed_paise - received - data["received_paise"]
        reminder = session.get(Reminder, invoice.id)
        if reminder and remaining == 0:
            reminder.state = "resolved"
        result = {
            "id": uid(),
            "invoice_id": invoice.id,
            "job_id": invoice.job_id,
            "payment_id": payment_id,
            "outstanding_paise": remaining,
        }
        operation = Operation(
            id=result["id"],
            business_id=business,
            draft_id=draft.id,
            key=key,
            digest=digest,
            result=result,
        )
        session.add(operation)
        session.flush()
        session.add(
            Audit(
                id=uid(),
                business_id=business,
                operation_id=operation.id,
                event="job_confirmed" if data["kind"] == "job" else "payment_confirmed",
                recorded_at=self.clock(),
            )
        )
        draft.state = "saved"
        return result
