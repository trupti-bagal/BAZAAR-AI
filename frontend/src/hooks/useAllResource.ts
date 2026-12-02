import { useCallback, useEffect, useRef, useState } from "react";
import { apiRequest, queryString } from "../lib/api";
import { errorMessage } from "../lib/format";
import type { Paginated } from "../types/api";

interface AllResourceState<T> {
  data: T[] | null;
  loading: boolean;
  error: string | null;
  /** Resolves true when every page refreshed successfully. */
  reload: () => Promise<boolean>;
  setData: (value: T[] | null) => void;
}

/** Fetch every page of a real paginated backend endpoint for client-side cataloguing. */
export function useAllResource<T>(
  path: string | null,
  token?: string | null,
): AllResourceState<T> {
  const [data, setData] = useState<T[] | null>(null);
  const [loading, setLoading] = useState(Boolean(path));
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);
  const mounted = useRef(true);
  const previousPath = useRef<string | null | undefined>(undefined);
  const reloadResolvers = useRef<Array<(ok: boolean) => void>>([]);

  const settleReload = useCallback((ok: boolean) => {
    const resolvers = reloadResolvers.current;
    reloadResolvers.current = [];
    resolvers.forEach((resolve) => resolve(ok));
  }, []);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      settleReload(false);
    };
  }, [settleReload]);

  const reload = useCallback(
    () =>
      new Promise<boolean>((resolve) => {
        reloadResolvers.current.push(resolve);
        setVersion((value) => value + 1);
      }),
    [],
  );

  useEffect(() => {
    if (!path) {
      previousPath.current = null;
      setData(null);
      setLoading(false);
      setError(null);
      settleReload(false);
      return;
    }

    const activePath = path;
    const controller = new AbortController();
    const pathChanged = previousPath.current !== path;
    previousPath.current = path;
    if (pathChanged) {
      setData(null);
      settleReload(false);
    }
    setLoading(true);
    setError(null);

    function pagePath(page: number) {
      const query = queryString({ page, page_size: 100 });
      return `${activePath}${activePath.includes("?") ? query.replace("?", "&") : query}`;
    }

    async function load() {
      try {
        const first = await apiRequest<Paginated<T>>(pagePath(1), {
          token: token ?? undefined,
          signal: controller.signal,
        });
        const all = [...first.data];
        for (let page = 2; page <= first.meta.total_pages; page += 1) {
          if (controller.signal.aborted) return;
          const next = await apiRequest<Paginated<T>>(pagePath(page), {
            token: token ?? undefined,
            signal: controller.signal,
          });
          all.push(...next.data);
        }
        const ok = !controller.signal.aborted && mounted.current;
        if (ok) setData(all);
        settleReload(ok);
      } catch (cause) {
        if (controller.signal.aborted || !mounted.current) {
          settleReload(false);
          return;
        }
        setError(errorMessage(cause));
        settleReload(false);
      } finally {
        if (!controller.signal.aborted && mounted.current) setLoading(false);
      }
    }

    void load();
    return () => controller.abort();
  }, [path, token, version, settleReload]);

  return { data, loading, error, reload, setData };
}
