import { request, withQuery } from "./api";

export const songsRepository = {
  list({ signal } = {}) {
    return request("/songs", { signal });
  },

  get(songId, { signal } = {}) {
    return request(`/songs/${songId}`, { signal });
  },

  candidates(songId, { purpose = null, signal } = {}) {
    return request(
      withQuery(`/songs/${songId}/candidates`, { purpose }),
      { signal },
    );
  },

  update(songId, changes, { signal } = {}) {
    return request(`/songs/${songId}`, {
      method: "PATCH",
      body: changes,
      signal,
    });
  },

  updateTags(songId, categoryId, tagIds, { signal } = {}) {
    return request(`/songs/${songId}/tags/${categoryId}`, {
      method: "PUT",
      body: { tag_ids: tagIds },
      signal,
    });
  },

  createFromSample(sampleId, { signal } = {}) {
    return request(`/songs/from-sample/${sampleId}`, {
      method: "POST",
      signal,
    });
  },

  createFromSamples(sampleIds, { signal } = {}) {
    return request("/songs/from-samples", {
      method: "POST",
      body: { sample_ids: sampleIds },
      signal,
    });
  },
};
