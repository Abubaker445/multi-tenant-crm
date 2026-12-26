import { useCallback, useEffect, useState } from "react";

import { api, query } from "./api.js";

const PAGE_SIZE = 20;

export function useList(path, filters = {}) {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [version, setVersion] = useState(0);
  const [state, setState] = useState({ rows: null, count: 0, error: null });
  const params = query({ ...filters, search, page: String(page), page_size: String(PAGE_SIZE) });

  useEffect(() => {
    const controller = new AbortController();
    // Debounce search input requests.
    const timer = setTimeout(async () => {
      try {
        const data = await api(`${path}${params}`, { signal: controller.signal });
        if (!controller.signal.aborted)
          setState({ rows: data.results, count: data.count, error: null });
      } catch (error) {
        if (controller.signal.aborted) return;
        // Step back a page if deleting the last item left the current page empty.
        if (error.status === 404 && page > 1) setPage(page - 1);
        else setState((old) => ({ ...old, error }));
      }
    }, 200);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [path, params, page, version]);

  return {
    ...state,
    search,
    page,
    pages: Math.max(1, Math.ceil(state.count / PAGE_SIZE)),
    setPage,
    setSearch: (value) => {
      setSearch(value);
      setPage(1);
    },
    reload: useCallback(() => setVersion((value) => value + 1), []),
  };
}
