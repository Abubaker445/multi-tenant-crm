import { useState } from "react";

const ROLE_TABLE = [
  ["Manage companies", "Yes", "No", "No"],
  ["Manage the company's users", "No", "Yes", "No"],
  ["View, add and edit customers", "No", "Yes", "Yes"],
  ["Delete customers", "No", "Yes", "No"],
  ["Manage leads", "No", "Yes", "Yes"],
  ["Read the audit log", "No", "Yes", "No"],
];

const PARTS = [
  [
    "frontend/",
    "React app. Talks to the API only through src/api.js, which adds and refreshes the token.",
  ],
  ["config/", "Settings read from .env, and the URL routes."],
  [
    "apps/common/",
    "Tenant filter, audited writes, permissions and the error format that every endpoint shares.",
  ],
  ["apps/tenants/", "Companies, activation and the first admin."],
  ["apps/accounts/", "Users, sign-in and JWT authentication."],
  ["apps/crm/", "Customers and leads."],
  ["apps/audit/", "The append-only audit log."],
];

function Diagram({ src, alt, width }) {
  const [zoom, setZoom] = useState(false);
  return (
    <figure className="diagram">
      <div className="tools">
        <button aria-pressed={zoom} onClick={() => setZoom(!zoom)}>
          {zoom ? "Fit to page" : "Full size"}
        </button>
        <a href={src} target="_blank" rel="noreferrer">
          Open the image on its own
        </a>
      </div>
      <div className="canvas" tabIndex={0} role="group" aria-label={alt}>
        <img src={src} alt={alt} style={zoom ? { width, maxWidth: "none" } : undefined} />
      </div>
    </figure>
  );
}

export function Architecture() {
  return (
    <article className="docs">
      <h1>Architecture</h1>
      <p>
        One application and one PostgreSQL database serve many companies. Each company, called a
        tenant, sees only its own users, customers, leads and audit log.
      </p>

      <h2>The whole app</h2>
      <Diagram
        src="/diagrams/architecture.svg"
        width={1600}
        alt="The browser calls the Django API, which checks the token, the role and the tenant before it reads or writes PostgreSQL."
      />

      <h2>What happens to one request</h2>
      <p>Tenant isolation rests on four checks. If one had a bug, the next would still hold.</p>
      <ol>
        <li>
          <strong>Who is calling?</strong> The JWT identifies the user. Role, company and active
          state are read from the database each time, never from the token.
        </li>
        <li>
          <strong>Which rows exist for them?</strong> Every query is filtered by the user's company.
          Another company's record gives the same 404 as one that doesn't exist.
        </li>
        <li>
          <strong>Is the data allowed?</strong> A request that names a tenant is refused, and
          references resolve only inside the caller's company.
        </li>
        <li>
          <strong>Does the database agree?</strong> Composite foreign keys make PostgreSQL refuse
          any link between two companies.
        </li>
      </ol>
      <Diagram
        src="/diagrams/request.svg"
        width={1500}
        alt="Sequence of an update: the app sends the token and data, the API loads the user, locks the row inside the tenant, saves the change and the audit entry together, and answers."
      />

      <h2>Who can do what</h2>
      <div className="canvas">
        <table className="plain">
          <thead>
            <tr>
              <th>Permission</th>
              <th>Super Admin</th>
              <th>Tenant Admin</th>
              <th>Employee</th>
            </tr>
          </thead>
          <tbody>
            {ROLE_TABLE.map(([name, ...cells]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                {cells.map((cell, index) => (
                  <td key={index}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Where the code lives</h2>
      <dl className="facts">
        {PARTS.map(([name, text]) => (
          <div key={name}>
            <dt>
              <code>{name}</code>
            </dt>
            <dd>{text}</dd>
          </div>
        ))}
      </dl>
      <p>
        The reasons behind each decision are in <code>docs/ARCHITECTURE.md</code>. Every endpoint is
        listed in the <a href="/api/docs/">API reference</a>.
      </p>
    </article>
  );
}

export function ErDiagram() {
  return (
    <article className="docs">
      <h1>ER diagram</h1>
      <p>
        Five tables. Users, customers, leads and audit entries each carry a <code>tenant_id</code>.
      </p>
      <Diagram
        src="/diagrams/er-diagram.svg"
        width={1500}
        alt="Entity relationship diagram of tenant, user, customer, lead and audit log. The relationships are listed below."
      />
      <h2>Relationships</h2>
      <ul>
        <li>A tenant has many users, customers, leads and audit entries.</li>
        <li>A customer can have many leads. A lead can exist before there is a customer.</li>
        <li>A lead can be assigned to one user. Each customer and lead records who created it.</li>
        <li>Each audit entry records the user who made the change.</li>
      </ul>
      <h2>Rules the database enforces</h2>
      <ul>
        <li>
          <strong>Same company only.</strong> A lead's customer, assignee and author must belong to
          the lead's tenant. The foreign keys include <code>tenant_id</code>.
        </li>
        <li>
          <strong>Emails are unique within a company</strong>, for users and for customers.
        </li>
        <li>
          <strong>Only a Super Admin has no tenant.</strong> Every other user must have one.
        </li>
        <li>
          <strong>Audit entries are permanent.</strong> A trigger refuses to change or delete them.
        </li>
      </ul>
    </article>
  );
}
