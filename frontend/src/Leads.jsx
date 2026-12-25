import { useEffect, useState } from "react";

import { api, query } from "./api.js";
import { Field, ListBody, ListTools, RecordPanel, Tabs } from "./ui.jsx";
import { useList } from "./useList.js";

const PATH = "/leads/";
const STATUSES = {
  new: "New",
  contacted: "Contacted",
  qualified: "Qualified",
  won: "Won",
  lost: "Lost",
};
// Same rules as Lead.TRANSITIONS on the server, which has the final say.
const NEXT = {
  new: ["contacted", "lost"],
  contacted: ["qualified", "lost"],
  qualified: ["won", "lost"],
  won: [],
  lost: ["contacted"],
};
const money = new Intl.NumberFormat(undefined, { minimumFractionDigits: 2 });

function clean({ customer, assigned_to, estimated_value, ...rest }) {
  return {
    ...rest,
    customer: customer || null,
    assigned_to: assigned_to || null,
    // The API returns "2500.00"; match that so an untouched value is not seen as a change.
    estimated_value: estimated_value ? Number(estimated_value).toFixed(2) : null,
  };
}

export default function Leads({ me }) {
  const [status, setStatus] = useState("");
  const list = useList(PATH, { status });
  const [open, setOpen] = useState(null); // null, "new" or a lead id
  const [message, setMessage] = useState({ text: "" });

  async function move(lead, next) {
    try {
      await api(`${PATH}${lead.id}/`, { method: "PATCH", body: { status: next } });
      setMessage({ text: `${lead.title} moved to ${STATUSES[next]}.` });
    } catch (error) {
      setMessage({ text: [error.fields.status].flat()[0] || error.message, failed: true });
    }
    list.reload();
  }

  function filter(value) {
    setStatus(value);
    list.setPage(1);
  }

  return (
    <>
      <div className="title">
        <h1>Leads</h1>
        <button className="primary" onClick={() => setOpen("new")}>
          Add lead
        </button>
      </div>
      <p className={message.failed ? "status error" : "status"} role="status">
        {message.text}
      </p>
      <ListTools list={list} label="Search by title, contact or customer">
        <Tabs
          label="Filter by status"
          options={{ "": "All", ...STATUSES }}
          value={status}
          onChange={filter}
        />
      </ListTools>
      <ListBody
        list={list}
        empty={
          list.search || status ? "No leads match this search." : "No leads yet. Add the first one."
        }
      >
        <table>
          <thead>
            <tr>
              <th>Lead</th>
              <th>Customer</th>
              <th>Assigned to</th>
              <th className="number">Value</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {list.rows?.map((lead) => (
              <tr key={lead.id}>
                <td>
                  <button className="link" onClick={() => setOpen(lead.id)}>
                    {lead.title}
                  </button>
                </td>
                <td data-label="Customer">{lead.customer_name || lead.contact_name}</td>
                <td data-label="Assigned to">{lead.assigned_to_name}</td>
                <td data-label="Value" className="number">
                  {lead.estimated_value && money.format(lead.estimated_value)}
                </td>
                <td data-label="Status">
                  <select
                    className={`badge ${lead.status}`}
                    aria-label={`Status of ${lead.title}`}
                    value={lead.status}
                    disabled={NEXT[lead.status].length === 0}
                    onChange={(event) => move(lead, event.target.value)}
                  >
                    {[lead.status, ...NEXT[lead.status]].map((value) => (
                      <option key={value} value={value}>
                        {STATUSES[value]}
                      </option>
                    ))}
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListBody>
      {open && (
        <RecordPanel
          title={open === "new" ? "Add lead" : "Edit lead"}
          path={PATH}
          id={open === "new" ? null : open}
          clean={clean}
          canDelete
          onClose={() => setOpen(null)}
          onDone={(text) => {
            setOpen(null);
            setMessage({ text });
            list.reload();
          }}
        >
          {(errors, record) => <LeadFields me={me} record={record} errors={errors} />}
        </RecordPanel>
      )}
    </>
  );
}

function LeadFields({ me, record, errors }) {
  const [assignee, setAssignee] = useState(record?.assigned_to || "");
  const people = useAssignees(me, record);
  return (
    <>
      <Field
        label="Title"
        name="title"
        defaultValue={record?.title}
        error={errors.title}
        maxLength={200}
        required
      />
      <CustomerPicker record={record} error={errors.customer} />
      <Field
        label="Contact name"
        name="contact_name"
        defaultValue={record?.contact_name}
        error={errors.contact_name}
        maxLength={200}
      />
      <Field
        label="Contact email"
        name="contact_email"
        type="email"
        defaultValue={record?.contact_email}
        error={errors.contact_email}
      />
      <Field
        label="Contact phone"
        name="contact_phone"
        type="tel"
        defaultValue={record?.contact_phone}
        error={errors.contact_phone}
        maxLength={40}
      />
      <Field
        label="Source"
        name="source"
        defaultValue={record?.source}
        error={errors.source}
        hint="Where the lead came from, such as Referral."
        maxLength={100}
      />
      <Field
        label="Estimated value"
        name="estimated_value"
        type="number"
        min="0"
        max="9999999999.99"
        step="0.01"
        defaultValue={record?.estimated_value ?? ""}
        error={errors.estimated_value}
      />
      <Field
        as="select"
        label="Assigned to"
        name="assigned_to"
        value={assignee}
        onChange={(event) => setAssignee(event.target.value)}
        error={errors.assigned_to}
      >
        <option value="">Nobody</option>
        {people.map(([id, name]) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </Field>
      <Field
        as="textarea"
        label="Notes"
        name="notes"
        rows={4}
        defaultValue={record?.notes}
        error={errors.notes}
        maxLength={5000}
      />
    </>
  );
}

/**
 * Only a Tenant Admin may list users, so an employee can pick themselves or keep
 * whoever is already assigned.
 */
function useAssignees(me, record) {
  const [users, setUsers] = useState([]);
  useEffect(() => {
    if (me.role !== "tenant_admin") return undefined;
    const controller = new AbortController();
    (async () => {
      const all = [];
      for (let page = 1, more = true; more; page += 1) {
        const data = await api(
          `/users/${query({ is_active: "true", page_size: "100", page: String(page) })}`,
          { signal: controller.signal },
        );
        all.push(...data.results);
        more = data.next !== null;
      }
      setUsers(all);
    })().catch(() => {}); // Still usable without the list: yourself and the current assignee.
    return () => controller.abort();
  }, [me.role]);

  const people = new Map([[me.id, `${me.full_name} (you)`]]);
  if (record?.assigned_to && !people.has(record.assigned_to))
    people.set(record.assigned_to, record.assigned_to_name);
  for (const user of users) if (!people.has(user.id)) people.set(user.id, user.full_name);
  return [...people];
}

/** Searches on the server, so it works however many customers there are. */
function CustomerPicker({ record, error }) {
  const [selected, setSelected] = useState(
    record?.customer ? { id: record.customer, name: record.customer_name } : null,
  );
  const [text, setText] = useState("");
  const [matches, setMatches] = useState(null);

  useEffect(() => {
    setMatches(null);
    if (!text.trim()) return undefined;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      api(`/customers/${query({ search: text, page_size: "6", ordering: "name" })}`, {
        signal: controller.signal,
      })
        .then((data) => setMatches(data.results))
        .catch(() => {});
    }, 200);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [text]);

  return (
    <div className="picker">
      <input type="hidden" name="customer" value={selected?.id || ""} />
      {selected ? (
        <div className="field">
          <span className="label">Customer</span>
          <div className="chosen">
            {selected.name}
            <button type="button" onClick={() => setSelected(null)}>
              Change
            </button>
          </div>
          {error && <small className="error">{[].concat(error).join(" ")}</small>}
        </div>
      ) : (
        <>
          <Field
            label="Customer"
            type="search"
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => event.key === "Enter" && event.preventDefault()}
            hint="Type a name to search. Leave empty if they are not a customer yet."
            error={error}
            autoComplete="off"
          />
          {matches && (
            <ul>
              {matches.map((customer) => (
                <li key={customer.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setSelected(customer);
                      setText("");
                    }}
                  >
                    {customer.name}
                    {customer.company && <small>{customer.company}</small>}
                  </button>
                </li>
              ))}
              {matches.length === 0 && <li>No customer found.</li>}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
