import { useState } from "react";

import { Field, ListBody, ListTools, RecordPanel } from "./ui.jsx";
import { useList } from "./useList.js";

const PATH = "/customers/";
const clean = (values) => ({ ...values, email: values.email.toLowerCase() });

export default function Customers({ me }) {
  const list = useList(PATH);
  const [open, setOpen] = useState(null); // null, "new" or a customer id
  const [message, setMessage] = useState("");
  const id = open === "new" ? null : open;

  return (
    <>
      <div className="title">
        <h1>Customers</h1>
        <button className="primary" onClick={() => setOpen("new")}>
          Add customer
        </button>
      </div>
      <p className="status" role="status">
        {message}
      </p>
      <ListTools list={list} label="Search by name, email, phone or company" />
      <ListBody
        list={list}
        empty={
          list.search ? "No customers match this search." : "No customers yet. Add the first one."
        }
      >
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Company</th>
              <th>Email</th>
              <th>Phone</th>
            </tr>
          </thead>
          <tbody>
            {list.rows?.map((row) => (
              <tr key={row.id}>
                <td>
                  <button className="link" onClick={() => setOpen(row.id)}>
                    {row.name}
                  </button>
                </td>
                <td data-label="Company">{row.company}</td>
                <td data-label="Email">{row.email}</td>
                <td data-label="Phone">{row.phone}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListBody>
      {open && (
        <RecordPanel
          title={id ? "Edit customer" : "Add customer"}
          path={PATH}
          id={id}
          clean={clean}
          canDelete={me.role === "tenant_admin"}
          deleteConflict="This customer still has leads. Delete those leads or unlink them first."
          onClose={() => setOpen(null)}
          onDone={(text) => {
            setOpen(null);
            setMessage(text);
            list.reload();
          }}
        >
          {(errors, record) => (
            <>
              <Field
                label="Name"
                name="name"
                defaultValue={record?.name}
                error={errors.name}
                maxLength={200}
                required
              />
              <Field
                label="Company"
                name="company"
                defaultValue={record?.company}
                error={errors.company}
                maxLength={200}
              />
              <Field
                label="Email"
                name="email"
                type="email"
                defaultValue={record?.email}
                error={errors.email}
              />
              <Field
                label="Phone"
                name="phone"
                type="tel"
                defaultValue={record?.phone}
                error={errors.phone}
                maxLength={40}
              />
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
          )}
        </RecordPanel>
      )}
    </>
  );
}
