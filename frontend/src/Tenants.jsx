import { useState } from "react";

import { api } from "./api.js";
import {
  Alert,
  ConfirmButton,
  Field,
  formValues,
  ListBody,
  ListTools,
  Panel,
  RecordPanel,
  Tabs,
} from "./ui.jsx";
import { useList } from "./useList.js";

const PATH = "/tenants/";
const day = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" });
const toSlug = (name) =>
  name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

/** Super Admin: companies, their status and their first administrator. */
export default function Tenants() {
  const [active, setActive] = useState("");
  const list = useList(PATH, { is_active: active });
  const [open, setOpen] = useState(null); // null, "new" or a tenant id
  const [adminFor, setAdminFor] = useState(null);
  const [message, setMessage] = useState({ text: "" });

  async function toggle(tenant) {
    const action = tenant.is_active ? "deactivate" : "activate";
    try {
      await api(`${PATH}${tenant.id}/${action}/`, { method: "POST" });
      setMessage({ text: `${tenant.name} ${action}d.` });
    } catch (error) {
      setMessage({ text: error.message, failed: true });
    }
    list.reload();
  }

  return (
    <>
      <div className="title">
        <h1>Companies</h1>
        <button className="primary" onClick={() => setOpen("new")}>
          Add company
        </button>
      </div>
      <p className={message.failed ? "status error" : "status"} role="status">
        {message.text}
      </p>
      <ListTools list={list} label="Search by name or short name">
        <Tabs
          label="Filter by status"
          options={{ "": "All", true: "Active", false: "Deactivated" }}
          value={active}
          onChange={(value) => {
            setActive(value);
            list.setPage(1);
          }}
        />
      </ListTools>
      <ListBody
        list={list}
        empty={
          list.search || active ? "No companies match." : "No companies yet. Add the first one."
        }
      >
        <table>
          <thead>
            <tr>
              <th>Company</th>
              <th>Short name</th>
              <th>Added</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {list.rows?.map((tenant) => (
              <tr key={tenant.id}>
                <td>
                  <button className="link" onClick={() => setOpen(tenant.id)}>
                    {tenant.name}
                  </button>
                </td>
                <td data-label="Short name">{tenant.slug}</td>
                <td data-label="Added">{day.format(new Date(tenant.created_at))}</td>
                <td data-label="Status">
                  <span className={`badge ${tenant.is_active ? "won" : "lost"}`}>
                    {tenant.is_active ? "Active" : "Deactivated"}
                  </span>
                </td>
                <td className="row-actions">
                  <button onClick={() => setAdminFor(tenant)}>Add first admin</button>
                  {tenant.is_active ? (
                    <ConfirmButton confirm="Lock out all users?" onConfirm={() => toggle(tenant)}>
                      Deactivate
                    </ConfirmButton>
                  ) : (
                    <button onClick={() => toggle(tenant)}>Activate</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListBody>
      {open && (
        <RecordPanel
          title={open === "new" ? "Add company" : "Edit company"}
          path={PATH}
          id={open === "new" ? null : open}
          onClose={() => setOpen(null)}
          onDone={(text, tenant) => {
            // A new company is unusable without an administrator, so ask for one next.
            if (open === "new") setAdminFor(tenant);
            setOpen(null);
            setMessage({ text });
            list.reload();
          }}
        >
          {(errors, record) => <TenantFields record={record} errors={errors} />}
        </RecordPanel>
      )}
      {adminFor && (
        <FirstAdminPanel
          tenant={adminFor}
          onClose={() => setAdminFor(null)}
          onDone={(user) => {
            setMessage({
              text: `${user.email} can now sign in with the company short name ${adminFor.slug}.`,
            });
            setAdminFor(null);
          }}
        />
      )}
    </>
  );
}

function TenantFields({ record, errors }) {
  const [slug, setSlug] = useState(record?.slug || "");
  const [typed, setTyped] = useState(Boolean(record));
  return (
    <>
      <Field
        label="Company name"
        name="name"
        defaultValue={record?.name}
        onChange={(event) => typed || setSlug(toSlug(event.target.value))}
        error={errors.name}
        maxLength={200}
        required
      />
      <Field
        label="Short name"
        name="slug"
        value={slug}
        onChange={(event) => {
          setTyped(true);
          setSlug(event.target.value.toLowerCase());
        }}
        hint={
          record
            ? "People type this to sign in. If you change it, the old one stops working."
            : "People type this to sign in. Use letters, numbers and hyphens."
        }
        error={errors.slug}
        autoCapitalize="none"
        maxLength={63}
        required
      />
    </>
  );
}

function FirstAdminPanel({ tenant, onClose, onDone }) {
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    const body = formValues(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      onDone(await api(`${PATH}${tenant.id}/first-admin/`, { method: "POST", body }));
    } catch (failure) {
      if (failure.status === 409)
        failure.message = `${tenant.name} already has an administrator, who can add more users.`;
      setError(failure);
      setBusy(false);
    }
  }

  const errors = error?.fields || {};
  return (
    <Panel title={`First admin for ${tenant.name}`} onClose={onClose}>
      {(close) => (
        <form onSubmit={submit}>
          <Alert error={error} />
          <p>This person manages the company's users. It can be done once per company.</p>
          <Field
            label="Full name"
            name="full_name"
            error={errors.full_name}
            maxLength={200}
            required
          />
          <Field
            label="Email"
            name="email"
            type="email"
            error={errors.email}
            autoComplete="off"
            required
          />
          <Field
            label="Password"
            name="password"
            type="password"
            hint="At least 8 characters, not common and not similar to the name or email."
            error={errors.password}
            autoComplete="new-password"
            required
          />
          <div className="actions">
            <button className="primary" disabled={busy}>
              Add admin
            </button>
            <button type="button" onClick={close}>
              Not now
            </button>
          </div>
        </form>
      )}
    </Panel>
  );
}
