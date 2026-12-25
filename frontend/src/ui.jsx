import { useEffect, useId, useRef, useState } from "react";

import { api } from "./api.js";

export const formValues = (form) => Object.fromEntries(new FormData(form));

export function Field({ label, hint, error, as: Tag = "input", children, ...props }) {
  const id = useId();
  const note = error ? [].concat(error).join(" ") : hint;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <Tag
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={note ? `${id}-note` : undefined}
        {...props}
      >
        {children}
      </Tag>
      {note && (
        <small id={`${id}-note`} className={error ? "error" : undefined}>
          {note}
        </small>
      )}
    </div>
  );
}

export function ListTools({ list, label, children }) {
  return (
    <div className="tools">
      <input
        type="search"
        aria-label={label}
        placeholder={label}
        value={list.search}
        onChange={(event) => list.setSearch(event.target.value)}
      />
      {children}
    </div>
  );
}

/** Shows errors, loading and empty states, and the pager under the table. */
export function ListBody({ list, empty, children }) {
  return (
    <>
      {list.error && (
        <p className="alert" role="alert">
          {list.error.message} <button onClick={list.reload}>Try again</button>
        </p>
      )}
      {!list.rows && !list.error && <p className="empty">Loading…</p>}
      {list.rows?.length === 0 && <p className="empty">{empty}</p>}
      {list.rows?.length > 0 && children}
      {list.pages > 1 && (
        <div className="pager">
          <button disabled={list.page === 1} onClick={() => list.setPage(list.page - 1)}>
            Previous
          </button>
          <span>
            Page {list.page} of {list.pages}
          </span>
          <button disabled={list.page >= list.pages} onClick={() => list.setPage(list.page + 1)}>
            Next
          </button>
        </div>
      )}
    </>
  );
}

/** A side panel. The browser's own dialog keeps focus inside and closes on Escape. */
export function Panel({ title, onClose, children }) {
  const dialog = useRef(null);
  useEffect(() => {
    dialog.current.showModal();
  }, []);
  return (
    <dialog ref={dialog} className="panel" aria-label={title} onClose={onClose}>
      <h2>{title}</h2>
      {children(() => dialog.current.close())}
    </dialog>
  );
}

export function Alert({ error }) {
  if (!error) return null;
  return (
    <p className="alert" role="alert">
      {Object.keys(error.fields || {}).length ? "Check the fields marked below." : error.message}
    </p>
  );
}

/** Buttons that show which of several filter values is active. */
export function Tabs({ label, options, value, onChange }) {
  return (
    <div className="tabs" role="group" aria-label={label}>
      {Object.entries(options).map(([key, text]) => (
        <button key={key} type="button" aria-pressed={value === key} onClick={() => onChange(key)}>
          {text}
        </button>
      ))}
    </div>
  );
}

/** Asks for a second click before doing something that is hard to take back. */
export function ConfirmButton({ children, confirm, onConfirm, ...props }) {
  const [asking, setAsking] = useState(false);
  return (
    <button
      type="button"
      {...props}
      onBlur={() => setAsking(false)}
      onClick={() => {
        if (asking) onConfirm();
        setAsking(!asking);
      }}
    >
      {asking ? confirm : children}
    </button>
  );
}

/**
 * Create or edit one record in a side panel.
 * An edit loads the record again first, so it starts from current values, and sends only
 * the fields that changed, so it never overwrites the rest.
 */
export function RecordPanel({
  title,
  path,
  id,
  clean = (values) => values,
  canDelete,
  deleteConflict,
  onDone,
  onClose,
  children,
}) {
  const [record, setRecord] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!id) return undefined;
    const controller = new AbortController();
    api(`${path}${id}/`, { signal: controller.signal })
      .then(setRecord)
      .catch((failure) => {
        if (controller.signal.aborted) return;
        if (failure.status === 404) failure.message = "This record no longer exists.";
        setError(failure);
      });
    return () => controller.abort();
  }, [path, id]);

  async function run(action, message) {
    setBusy(true);
    setError(null);
    try {
      onDone(message, await action());
    } catch (failure) {
      setError(failure);
      setBusy(false);
    }
  }

  function save(event) {
    event.preventDefault();
    const values = clean(formValues(event.currentTarget));
    run(async () => {
      if (!id) return api(path, { method: "POST", body: values });
      const changed = Object.fromEntries(
        Object.entries(values).filter(([key, value]) => value !== record[key]),
      );
      if (Object.keys(changed).length === 0) return record;
      return api(`${path}${id}/`, { method: "PATCH", body: changed });
    }, "Saved.");
  }

  function remove() {
    run(async () => {
      try {
        await api(`${path}${id}/`, { method: "DELETE" });
      } catch (failure) {
        if (failure.status === 409 && deleteConflict) failure.message = deleteConflict;
        throw failure;
      }
    }, "Deleted.");
  }

  const ready = !id || record;
  return (
    <Panel title={title} onClose={onClose}>
      {(close) => (
        <form onSubmit={save}>
          <Alert error={error} />
          {ready ? children(error?.fields || {}, record) : !error && <p>Loading…</p>}
          <div className="actions">
            {ready && (
              <button className="primary" disabled={busy}>
                Save
              </button>
            )}
            <button type="button" onClick={close}>
              Cancel
            </button>
            {record && canDelete && (
              <ConfirmButton
                className="danger"
                disabled={busy}
                confirm="Delete permanently?"
                onConfirm={remove}
              >
                Delete
              </ConfirmButton>
            )}
          </div>
        </form>
      )}
    </Panel>
  );
}
