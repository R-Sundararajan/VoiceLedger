import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  CalendarDays,
  FileText,
  Search,
  Wallet,
  X,
} from "lucide-react";

export type Data = {
  kind?: string;
  customer?: string;
  service?: string;
  invoice_id?: string;
  completed_date?: string;
  billed_paise?: number;
  received_paise?: number;
  material_paise?: number;
  material_paid_paise?: number;
  method?: string;
  collection_date?: string;
  invoice_due_paise?: number;
  invoice_billed_paise?: number;
  choices?: { id: string; label: string }[];
};
export type Invoice = Data & { invoice_id: string; outstanding_paise: number };
export type Detail = Invoice & {
  payments: {
    id: string;
    recorded_at: number;
    amount_paise: number;
    method: string;
  }[];
};
export const money = (amount?: number | null) =>
  amount == null
    ? "Unknown"
    : new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        minimumFractionDigits: amount % 100 ? 2 : 0,
        maximumFractionDigits: 2,
      }).format(amount / 100);
const dateFmt = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "Asia/Kolkata",
});
export const dateLabel = (date?: string) =>
  date ? dateFmt.format(new Date(date + "T12:00:00+05:30")) : "No date set";
function dueLabel(date?: string) {
  if (!date) return "No collection date";
  const today = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
  return (
    (date < today ? "Overdue" : date === today ? "Due today" : "Upcoming") +
    " · " +
    dateLabel(date)
  );
}
export type Fields = { [name: string]: string | null };
export function ManualForm({
  data,
  disabled,
  focusFirst,
  onReview,
}: {
  data?: Data;
  disabled: boolean;
  focusFirst?: boolean;
  onReview: (fields: Fields) => void;
}) {
  const payment = data?.kind === "payment";
  const firstField = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (focusFirst) firstField.current?.focus();
  }, [focusFirst, payment]);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields: Fields = {};
    new FormData(event.currentTarget).forEach((value, key) => {
      fields[key] = String(value).trim() || null;
    });
    onReview(fields);
  }
  const amount = (name: string, label: string, paise?: number) => (
    <label>
      {label}
      <input
        name={name}
        ref={payment && name === "received" ? firstField : undefined}
        inputMode="decimal"
        pattern="[0-9]{1,8}(\.[0-9]{1,2})?"
        defaultValue={paise == null ? "" : String(paise / 100)}
        placeholder="Unknown"
      />
    </label>
  );
  return (
    <form className="manual" onSubmit={submit}>
      <h2>{payment ? "Payment details" : "Job details"}</h2>
      {payment && (
        <p>
          {data?.customer} · {data?.service} · {money(data?.invoice_due_paise)}{" "}
          due
        </p>
      )}
      <fieldset disabled={disabled}>
        <div className="fields">
          {!payment && (
            <>
              <label>
                Customer
                <input
                  ref={firstField}
                  name="customer"
                  maxLength={200}
                  defaultValue={data?.customer}
                  required
                />
              </label>
              <label>
                Work completed
                <input
                  name="service"
                  maxLength={200}
                  defaultValue={data?.service}
                  required
                />
              </label>
              {amount("billed", "Bill (₹)", data?.billed_paise)}
            </>
          )}
          {amount("received", "Received (₹)", data?.received_paise)}
          <label>
            Payment method
            <select name="method" defaultValue={data?.method || ""}>
              <option value="">Select method</option>
              <option value="cash">Cash</option>
              <option value="upi">UPI</option>
              <option value="bank">Bank transfer</option>
            </select>
          </label>
          {!payment && (
            <label>
              Collection date
              <input
                type="date"
                name="collection_date"
                defaultValue={data?.collection_date}
              />
            </label>
          )}
        </div>
        {!payment && (
          <details>
            <summary>Material expenses</summary>
            <div className="fields">
              {amount("material", "Material cost (₹)", data?.material_paise)}
              {amount(
                "material_paid",
                "Materials paid (₹)",
                data?.material_paid_paise,
              )}
            </div>
          </details>
        )}
        <button className="primary">
          Review {payment ? "payment" : "job"} <ArrowRight size={16} />
        </button>
      </fieldset>
    </form>
  );
}
export function LedgerList({
  collection,
  rows,
  pay,
  detail,
  disabled,
}: {
  collection: boolean;
  rows: Invoice[];
  pay: (r: Invoice) => void;
  detail: (r: Invoice) => void;
  disabled: boolean;
}) {
  const [query, setQuery] = useState("");
  const filtered = rows.filter((r) =>
    [r.customer, r.service, r.invoice_id]
      .join(" ")
      .toLocaleLowerCase()
      .includes(query.trim().toLocaleLowerCase()),
  );
  return (
    <section className="paper ledger-list">
      <div className="list-head">
        <h2>
          {collection ? "Open invoices" : "Invoices"}{" "}
          <small>{rows.length}</small>
        </h2>
        {!collection && (
          <label className="search">
            <Search size={17} />
            <input
              type="search"
              placeholder="Search customer, job or invoice"
              aria-label="Search saved jobs"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
        )}
      </div>
      {(collection
        ? [...filtered].sort((a, b) =>
            (a.collection_date || "9999").localeCompare(
              b.collection_date || "9999",
            ),
          )
        : filtered
      ).map((r) => (
        <article className="ledger-row" key={r.invoice_id}>
          <div>
            <h3>{r.customer}</h3>
            <p>
              {r.service} · #{r.invoice_id.slice(0, 8)}
            </p>
            <small>
              {collection
                ? dueLabel(r.collection_date)
                : dateLabel(r.completed_date)}
            </small>
          </div>
          <div className="row-money">
            <strong>
              {money(collection ? r.outstanding_paise : r.billed_paise)}
            </strong>
            <small>
              {collection
                ? "Outstanding"
                : r.outstanding_paise
                  ? money(r.outstanding_paise) + " due"
                  : "Paid in full"}
            </small>
          </div>
          <button
            disabled={disabled}
            onClick={() => (collection ? pay(r) : detail(r))}
          >
            {collection ? "Record payment" : "View invoice"}{" "}
            <ArrowUpRight size={15} />
          </button>
        </article>
      ))}
      {!filtered.length && (
        <div className="empty">
          {collection ? <Wallet /> : <FileText />}
          <h3>
            {query
              ? "No matching jobs"
              : collection
                ? "No money to collect"
                : "No saved jobs yet"}
          </h3>
          <p>
            {query
              ? "Try another name or job."
              : collection
                ? "Invoices with a remaining balance appear here."
                : "Confirm a job to add its invoice here."}
          </p>
        </div>
      )}
    </section>
  );
}
export function InvoiceDetail({
  item,
  close,
  pay,
  disabled,
}: {
  item: Detail;
  close: () => void;
  pay: () => void;
  disabled: boolean;
}) {
  return (
    <section className="paper detail">
      <div className="section-head">
        <span className="label">Invoice #{item.invoice_id.slice(0, 8)}</span>
        <button onClick={close} aria-label="Close invoice">
          <X size={18} />
        </button>
      </div>
      <h2>{item.customer}</h2>
      <p>{item.service}</p>
      <small>
        <CalendarDays size={14} /> {dateLabel(item.completed_date)}
      </small>
      <dl>
        <div>
          <dt>Bill</dt>
          <dd>{money(item.billed_paise)}</dd>
        </div>
        <div>
          <dt>Total received</dt>
          <dd>{money(item.received_paise)}</dd>
        </div>
        <div className="balance">
          <dt>Remaining balance</dt>
          <dd>{money(item.outstanding_paise)}</dd>
        </div>
      </dl>
      <h3>Payment history</h3>
      {item.payments.length ? (
        item.payments.map((p) => (
          <div className="receipt" key={p.id}>
            <span>
              {dateFmt.format(new Date(p.recorded_at * 1000))} ·{" "}
              {p.method.toUpperCase()}
            </span>
            <strong>{money(p.amount_paise)}</strong>
          </div>
        ))
      ) : (
        <p>No receipts recorded.</p>
      )}
      {item.outstanding_paise > 0 && (
        <button disabled={disabled} onClick={pay}>
          Record payment <ArrowRight size={16} />
        </button>
      )}
    </section>
  );
}
