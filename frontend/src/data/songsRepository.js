import { request, withQuery } from "./api";

export const songsRepository = {
  list({ signal } = {}) {
    return request("/api/songs", { signal });
  },

  get(songId, { signal } = {}) {
    return request(`/api/songs/${songId}`, { signal });
  },

  candidates(songId, { purpose = null, signal } = {}) {
    return request(
      withQuery(`/api/songs/${songId}/candidates`, { purpose }),
      { signal },
    );
  },

  update(songId, changes, { signal } = {}) {
    return request(`/api/songs/${songId}`, {
      method: "PATCH",
      body: changes,
      signal,
    });
  },

  updateTags(songId, categoryId, tagIds, { signal } = {}) {
    return request(`/api/songs/${songId}/tags/${categoryId}`, {
      method: "PUT",
      body: { tag_ids: tagIds },
      signal,
    });
  },

  createFromSample(sampleId, { signal } = {}) {
    return request(`/api/songs/from-sample/${sampleId}`, {
      method: "POST",
      signal,
    });
  },

  createFromSamples(sampleIds, { signal } = {}) {
    return request("/api/songs/from-samples", {
      method: "POST",
      body: { sample_ids: sampleIds },
      signal,
    });
  },
};
