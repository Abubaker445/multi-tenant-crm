import { useEffect, useState } from "react";

import { api } from "./api.js";
import { Alert, Field, ListBody, ListTools, Panel } from "./ui.jsx";
import { useList } from "./useList.js";

const PATH = "/audit-logs/";
const ACTIONS = { create: "Created", update: "Updated", delete: "Deleted" };
const TYPES = { customer: "Customer", lead: "Lead", user: "User" };
const BADGES = { create: "won", update: "contacted", delete: "lost" };
const time = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

const label = (field) => field.replace(/_id$/, "").replaceAll("_", " ");
const show = (value) => {
  if (value === null || value === undefined || value === "") return "Empty";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
};

// The filters are days in the user's time zone; the API expects exact moments.
function dayStart(value, add = 0) {
  if (!value) return "";
  const date = new Date(`${value}T00:00`);
  date.setDate(date.getDate() + add);
  return date.toISOString();
}

/** Tenant Admin: who changed what, and when. Read-only by design. */
export default function AuditLog() {
  const [filters, setFilters] = useState({ action: "", type: "", from: "", to: "" });
  const [record, setRecord] = useState(null); // Limit the list to one customer, lead or user.
  const [open, setOpen] = useState(null);
  const list = useList(PATH, {
    action: filters.action,
    entity_type: filters.type,
    entity_id: record?.entity_id,
    created_after: dayStart(filters.from),
    created_before: dayStart(filters.to, 1),
  });

  const change = (event) => {
    setFilters({ ...filters, [event.target.name]: event.target.value });
    list.setPage(1);
  };
  const limitTo = (entry) => {
    setRecord(entry);
    setOpen(null);
    list.setPage(1);
  };

  return (
    <>
      <div className="title">
        <h1>Audit log</h1>
      </div>
      <p className="status">Every change to customers, leads and users. Entries can't be edited.</p>
      <ListTools list={list} label="Search by who made the change" />
      <div className="filters">
        <Field as="select" label="Action" name="action" value={filters.action} onChange={change}>
          <option value="">All</option>
          {Object.entries(ACTIONS).map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </Field>
        <Field as="select" label="Record type" name="type" value={filters.type} onChange={change}>
          <option value="">All</option>
          {Object.entries(TYPES).map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </Field>
        <Field label="From" name="from" type="date" value={filters.from} onChange={change} />
        <Field label="To" name="to" type="date" value={filters.to} onChange={change} />
      </div>
      {record && (
        <p className="scope">
          Showing the history of one {TYPES[record.entity_type].toLowerCase()}.{" "}
          <button onClick={() => limitTo(null)}>Show all records</button>
        </p>
      )}
      <ListBody list={list} empty="No changes match. Changes appear here as soon as they are made.">
        <table>
          <thead>
            <tr>
              <th>When</th>
              <th>Who</th>
              <th>Action</th>
              <th>Record</th>
              <th>Fields</th>
            </tr>
          </thead>
          <tbody>
            {list.rows?.map((entry) => (
              <tr key={entry.id}>
                <td>
                  <button className="link" onClick={() => setOpen(entry.id)}>
                    {time.format(new Date(entry.created_at))}
                  </button>
                </td>
                <td data-label="Who">{entry.actor_email}</td>
                <td data-label="Action">
                  <span className={`badge ${BADGES[entry.action]}`}>{ACTIONS[entry.action]}</span>
                </td>
                <td data-label="Record">{TYPES[entry.entity_type] || entry.entity_type}</td>
                <td data-label="Fields">{Object.keys(entry.changes).map(label).join(", ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListBody>
      {open && <EntryPanel id={open} onClose={() => setOpen(null)} onLimit={limitTo} />}
    </>
  );
}

function EntryPanel({ id, onClose, onLimit }) {
  const [entry, setEntry] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    api(`${PATH}${id}/`, { signal: controller.signal })
      .then(setEntry)
      .catch((failure) => controller.signal.aborted || setError(failure));
    return () => controller.abort();
  }, [id]);

  return (
    <Panel title="Change details" onClose={onClose}>
      {(close) => (
        <div className="details">
          <Alert error={error} />
          {!entry && !error && <p>Loading…</p>}
          {entry && (
            <>
              <p>
                {entry.actor_email} {ACTIONS[entry.action].toLowerCase()} a{" "}
                {(TYPES[entry.entity_type] || entry.entity_type).toLowerCase()} on{" "}
                {time.format(new Date(entry.created_at))}.
              </p>
              <dl className="changes">
                {Object.entries(entry.changes).map(([field, change]) => (
                  <div key={field}>
                    <dt>{label(field)}</dt>
                    {"changed" in change ? (
                      <dd>Changed. The value is never recorded.</dd>
                    ) : (
                      <>
                        {entry.action !== "create" && (
                          <dd>
                            <small>Before</small> {show(change.old)}
                          </dd>
                        )}
                        {entry.action !== "delete" && (
                          <dd>
                            <small>After</small> {show(change.new)}
                          </dd>
                        )}
                      </>
                    )}
                  </div>
                ))}
              </dl>
            </>
          )}
          <div className="actions">
            {entry && (
              <button className="primary" onClick={() => onLimit(entry)}>
                Show this record's history
              </button>
            )}
            <button onClick={close}>Close</button>
          </div>
        </div>
      )}
    </Panel>
  );
}
