import { request } from "./api";

export const ingestRepository = {
  start({ signal } = {}) {
    return request("/api/ingest", { method: "POST", signal });
  },

  status({ signal } = {}) {
    return request("/api/ingest/status", { signal });
  },
};
