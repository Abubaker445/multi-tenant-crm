import { useCallback, useEffect, useState } from "react";

import Account from "./Account.jsx";
import { api, hasSession, setSignedOutHandler } from "./api.js";
import AuditLog from "./AuditLog.jsx";
import Customers from "./Customers.jsx";
import { Architecture, ErDiagram } from "./Docs.jsx";
import Leads from "./Leads.jsx";
import Login from "./Login.jsx";
import Tenants from "./Tenants.jsx";
import Users, { ROLES } from "./Users.jsx";

// Hiding a page is only for convenience. The API checks every request itself.
const PAGES = {
  companies: { label: "Companies", page: Tenants, roles: ["super_admin"] },
  leads: { label: "Leads", page: Leads, roles: ["tenant_admin", "employee"] },
  customers: { label: "Customers", page: Customers, roles: ["tenant_admin", "employee"] },
  users: { label: "Users", page: Users, roles: ["tenant_admin"] },
  audit: { label: "Audit log", page: AuditLog, roles: ["tenant_admin"] },
};
// Readable without signing in, so the links can be shared.
const DOCS = {
  architecture: { label: "Architecture", page: Architecture },
  "er-diagram": { label: "ER diagram", page: ErDiagram },
};

// Each company gets its own colour, so it is always clear whose data is on screen.
function tenantHue(slug) {
  let hash = 0;
  for (const char of slug) hash = (hash * 31 + char.charCodeAt(0)) % 360;
  return hash;
}

const readRoute = () => window.location.hash.replace(/^#\/?/, "");

function useRoute() {
  const [route, setRoute] = useState(readRoute);
  useEffect(() => {
    const update = () => {
      setRoute(readRoute());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return route;
}

export default function App() {
  const route = useRoute();
  const [me, setMe] = useState(null);
  const [loading, setLoading] = useState(hasSession);
  const [notice, setNotice] = useState("");

  const loadMe = useCallback(async () => {
    try {
      setMe(await api("/auth/me/"));
      setNotice("");
    } catch (error) {
      setNotice(error.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setSignedOutHandler((message = "") => {
      setMe(null);
      setNotice(message);
      if (!DOCS[readRoute()]) window.location.hash = "";
    });
    if (hasSession()) loadMe();
  }, [loadMe]);

  if (loading) return <p className="center">Loading…</p>;

  const links = Object.entries(PAGES).filter(([, { roles }]) => me && roles.includes(me.role));
  let Page = DOCS[route]?.page;
  let current = route;
  if (!Page) {
    if (!me) return <Login notice={notice} onSignedIn={loadMe} />;
    if (route === "account") Page = Account;
    else {
      // An unknown page, or one this role cannot open, falls back to the role's first page.
      const found = links.find(([name]) => name === route) || links[0];
      current = found[0];
      Page = found[1].page;
    }
  }

  const link = ([name, { label }]) => (
    <a key={name} href={`#/${name}`} aria-current={name === current ? "page" : undefined}>
      {label}
    </a>
  );
  return (
    <div className="shell" style={{ "--hue": tenantHue(me?.tenant || "platform") }}>
      <header className="band">
        <strong className="tenant">{me ? me.tenant || "Platform" : "CRM"}</strong>
        <nav aria-label="Main">
          {links.map(link)}
          <span className="group">{Object.entries(DOCS).map(link)}</span>
        </nav>
        <div className="who">
          {me ? (
            <a href="#/account" aria-current={current === "account" ? "page" : undefined}>
              {me.full_name}
              <small>{ROLES[me.role]}</small>
            </a>
          ) : (
            <a href="#/">Sign in</a>
          )}
        </div>
      </header>
      <main>
        <Page me={me} reloadMe={loadMe} />
      </main>
    </div>
  );
}
