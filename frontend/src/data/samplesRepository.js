import { request } from "./api";

export const samplesRepository = {
  list({ signal } = {}) {
    return request("/samples", { signal });
  },

  update(sampleId, changes, { signal } = {}) {
    return request(`/samples/${sampleId}`, {
      method: "PATCH",
      body: changes,
      signal,
    });
  },

  updateTags(sampleId, categoryId, tagIds, { signal } = {}) {
    return request(`/samples/${sampleId}/tags/${categoryId}`, {
      method: "PUT",
      body: { tag_ids: tagIds },
      signal,
    });
  },

  assignToSong(sampleId, songId, { signal } = {}) {
    return request(`/samples/${sampleId}/song`, {
      method: "PATCH",
      body: { song_id: songId },
      signal,
    });
  },

  moveToInbox(sampleId, { signal } = {}) {
    return request(`/samples/${sampleId}/triage/inbox`, {
      method: "POST",
      signal,
    });
  },

  leaveUnassigned(sampleId, { signal } = {}) {
    return request(`/samples/${sampleId}/triage/unassigned`, {
      method: "POST",
      signal,
    });
  },

  duplicate(sampleId, { signal } = {}) {
    return request(`/samples/${sampleId}/duplicate`, {
      method: "POST",
      signal,
    });
  },

  delete(sampleId, { signal } = {}) {
    return request(`/samples/${sampleId}`, {
      method: "DELETE",
      signal,
    });
  },

  audioUrl(sampleOrId) {
    const sample = typeof sampleOrId === "object" ? sampleOrId : null;
    const sampleId = sample?.id ?? sampleOrId;
    const version = sample?.audio_version;
    const path = `/samples/${sampleId}/audio`;
    return version
      ? `${path}?v=${encodeURIComponent(version)}`
      : path;
  },
};
