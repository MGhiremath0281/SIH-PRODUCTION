import { useEffect, useState } from "react";
import { get } from "../services/apiClient";

const initialState = {
  data: null,
  error: null,
  loading: false
};

export function useApi(endpoint, options = { enabled: true }) {
  const [state, setState] = useState(initialState);
  const enabled = Boolean(endpoint) && options.enabled !== false;

  useEffect(() => {
    let isMounted = true;

    if (!enabled) {
      setState(initialState);
      return () => {
        isMounted = false;
      };
    }

    setState({ data: null, error: null, loading: true });

    get(endpoint)
      .then((payload) => {
        if (isMounted) {
          setState({ data: payload, error: null, loading: false });
        }
      })
      .catch((err) => {
        if (isMounted) {
          setState({ data: null, error: err.message, loading: false });
        }
      });

    return () => {
      isMounted = false;
    };
  }, [endpoint, enabled]);

  return state;
}
