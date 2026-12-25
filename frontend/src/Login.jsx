import { useState } from "react";

import { signIn } from "./api.js";
import { Field, formValues, Tabs } from "./ui.jsx";

export default function Login({ notice, onSignedIn }) {
  const [kind, setKind] = useState("company");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const platform = kind === "platform";

  async function submit(event) {
    event.preventDefault();
    const values = formValues(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      await signIn(values);
      await onSignedIn();
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }

  const wrong = platform
    ? "Email or password is wrong."
    : "Company short name, email or password is wrong.";
  const message =
    error?.code === "invalid_credentials"
      ? wrong
      : error?.status === 429
        ? "Too many attempts. Wait a minute, then try again."
        : error?.message || notice;

  return (
    <main className="login">
      <form onSubmit={submit}>
        <h1>{platform ? "Sign in as Super Admin" : "Sign in to your company's CRM"}</h1>
        <Tabs
          label="Account type"
          options={{ company: "Company user", platform: "Super Admin" }}
          value={kind}
          onChange={(value) => {
            setKind(value);
            setError(null);
          }}
        />
        {message && (
          <p className="alert" role="alert">
            {message}
          </p>
        )}
        {!platform && (
          <Field
            label="Company short name"
            name="tenant"
            hint="For example acme. This is not the long ID."
            error={error?.fields?.tenant}
            autoCapitalize="none"
            autoComplete="organization"
            required
          />
        )}
        <Field
          label="Email"
          name="email"
          type="email"
          error={error?.fields?.email}
          autoComplete="username"
          required
        />
        <Field
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
        />
        <button className="primary" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <nav aria-label="Documentation">
          <a href="#/architecture">Architecture</a>
          <a href="#/er-diagram">ER diagram</a>
          <a href="/api/docs/">API reference</a>
        </nav>
      </form>
    </main>
  );
}
