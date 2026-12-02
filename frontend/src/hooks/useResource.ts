import { useCallback, useEffect, useRef, useState } from "react";
import { apiRequest } from "../lib/api";
import { errorMessage } from "../lib/format";

interface ResourceState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  /** Resolves true when the refresh succeeded, false when it failed or was cancelled. */
  reload: () => Promise<boolean>;
  setData: (value: T | null) => void;
}

/** Fetch a real backend endpoint with loading, error and abort handling. */
export function useResource<T>(
  path: string | null,
  token?: string | null,
  dependencies: unknown[] = [],
): ResourceState<T> {
  const [data, setData] = useState<T | null>(null);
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

    const controller = new AbortController();
    const pathChanged = previousPath.current !== path;
    previousPath.current = path;
    // Clear stale rows when the query changes, but keep them if a refresh fails.
    if (pathChanged) {
      setData(null);
      settleReload(false);
    }
    setLoading(true);
    setError(null);

    apiRequest<T>(path, { token: token ?? undefined, signal: controller.signal })
      .then((result) => {
        if (!controller.signal.aborted && mounted.current) setData(result);
        settleReload(!controller.signal.aborted && mounted.current);
      })
      .catch((cause) => {
        if (controller.signal.aborted || !mounted.current) {
          settleReload(false);
          return;
        }
        setError(errorMessage(cause));
        settleReload(false);
      })
      .finally(() => {
        if (!controller.signal.aborted && mounted.current) setLoading(false);
      });

    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, token, version, ...dependencies]);

  return { data, loading, error, reload, setData };
}
