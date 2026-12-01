import { request } from "./api";

export const ingestRepository = {
  start({ signal } = {}) {
    return request("/ingest", { method: "POST", signal });
  },

  status({ signal } = {}) {
    return request("/ingest/status", { signal });
  },
};
