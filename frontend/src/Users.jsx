import { useState } from "react";

import { Field, ListBody, ListTools, RecordPanel, Tabs } from "./ui.jsx";
import { useList } from "./useList.js";

const PATH = "/users/";
export const ROLES = {
  super_admin: "Super Admin",
  tenant_admin: "Tenant Admin",
  employee: "Employee",
};

function clean({ password, is_active, email, ...rest }) {
  return {
    ...rest,
    email: email.toLowerCase(),
    is_active: is_active === "true",
    ...(password && { password }),
  };
}

/** Tenant Admin: the people in the company. */
export default function Users({ me, reloadMe }) {
  const [role, setRole] = useState("");
  const list = useList(PATH, { role });
  const [open, setOpen] = useState(null); // null, "new" or a user id
  const [message, setMessage] = useState("");

  return (
    <>
      <div className="title">
        <h1>Users</h1>
        <button className="primary" onClick={() => setOpen("new")}>
          Add user
        </button>
      </div>
      <p className="status" role="status">
        {message}
      </p>
      <ListTools list={list} label="Search by name or email">
        <Tabs
          label="Filter by role"
          options={{ "": "All", tenant_admin: "Tenant Admins", employee: "Employees" }}
          value={role}
          onChange={(value) => {
            setRole(value);
            list.setPage(1);
          }}
        />
      </ListTools>
      <ListBody list={list} empty="No users match this search.">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Email</th>
              <th>Role</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {list.rows?.map((user) => (
              <tr key={user.id}>
                <td>
                  <button className="link" onClick={() => setOpen(user.id)}>
                    {user.full_name}
                    {user.id === me.id && " (you)"}
                  </button>
                </td>
                <td data-label="Email">{user.email}</td>
                <td data-label="Role">{ROLES[user.role]}</td>
                <td data-label="Status">
                  <span className={`badge ${user.is_active ? "won" : "lost"}`}>
                    {user.is_active ? "Active" : "Deactivated"}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </ListBody>
      {open && (
        <RecordPanel
          title={open === "new" ? "Add user" : "Edit user"}
          path={PATH}
          id={open === "new" ? null : open}
          clean={clean}
          onClose={() => setOpen(null)}
          onDone={(text) => {
            if (open === me.id) reloadMe(); // Your own name, role or password may have changed.
            setOpen(null);
            setMessage(text);
            list.reload();
          }}
        >
          {(errors, record) => (
            <>
              <Field
                label="Full name"
                name="full_name"
                defaultValue={record?.full_name}
                error={errors.full_name}
                maxLength={200}
                required
              />
              <Field
                label="Email"
                name="email"
                type="email"
                defaultValue={record?.email}
                error={errors.email}
                autoComplete="off"
                required
              />
              <Field
                as="select"
                label="Role"
                name="role"
                defaultValue={record?.role || "employee"}
                error={errors.role}
              >
                <option value="employee">Employee</option>
                <option value="tenant_admin">Tenant Admin</option>
              </Field>
              <Field
                as="select"
                label="Status"
                name="is_active"
                defaultValue={String(record?.is_active ?? true)}
                hint="Users are deactivated, not deleted, so past records keep their author."
                error={errors.is_active}
              >
                <option value="true">Active</option>
                <option value="false">Deactivated</option>
              </Field>
              <Field
                label={record ? "New password" : "Password"}
                name="password"
                type="password"
                hint={
                  record
                    ? "Leave empty to keep the current one. A new password signs the user out everywhere."
                    : "At least 8 characters, not common and not similar to the name or email."
                }
                error={errors.password}
                autoComplete="new-password"
                required={!record}
              />
            </>
          )}
        </RecordPanel>
      )}
    </>
  );
}
