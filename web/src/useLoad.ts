import { useCallback, useEffect, useRef, useState } from "react";

type State<T> = { key: string | null; data: T | null; error: string | null };

// Load data whenever `key` changes, or on reload(); keeps the last value while reloading.
export function useLoad<T>(load: () => Promise<T>, key: string) {
  const [state, setState] = useState<State<T>>({ key: null, data: null, error: null });
  const [tick, setTick] = useState(0);
  const loadRef = useRef(load);
  useEffect(() => {
    loadRef.current = load;
  });

  useEffect(() => {
    let cancelled = false;
    loadRef.current().then(
      (data) => !cancelled && setState({ key, data, error: null }),
      (e: Error) => !cancelled && setState((s) => ({ ...s, key, error: e.message })),
    );
    return () => {
      cancelled = true;
    };
  }, [key, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  const setData = useCallback((data: T) => setState({ key, data, error: null }), [key]);
  const current = state.key === key;
  return {
    data: current ? state.data : null,
    error: current ? state.error : null,
    reload,
    setData,
  };
}
