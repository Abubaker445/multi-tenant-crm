import { signOut } from "./api.js";
import { ROLES } from "./Users.jsx";

const CAN = {
  super_admin:
    "Add, edit, activate and deactivate companies, and create each company's first admin.",
  tenant_admin: "Manage the company's users, customers and leads, and read the audit log.",
  employee: "Add and edit customers and leads. Only a Tenant Admin can delete a customer.",
};

export default function Account({ me }) {
  return (
    <>
      <h1>Your account</h1>
      <dl className="facts">
        <dt>Name</dt>
        <dd>{me.full_name}</dd>
        <dt>Email</dt>
        <dd>{me.email}</dd>
        <dt>Role</dt>
        <dd>{ROLES[me.role]}</dd>
        <dt>Company</dt>
        <dd>{me.tenant || "None. This account manages the platform."}</dd>
        <dt>You can</dt>
        <dd>{CAN[me.role]}</dd>
      </dl>
      <button onClick={signOut}>Sign out</button>
    </>
  );
}
