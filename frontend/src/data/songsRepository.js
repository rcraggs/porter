import { request, withQuery } from "./api";

export const songsRepository = {
  list({ signal } = {}) {
    return request("/api/songs", { signal });
  },

  get(songId, { signal } = {}) {
    return request(`/api/songs/${songId}`, { signal });
  },

  suggestions(songId, { purpose = null, matchTimeSignature = true, signal } = {}) {
    return request(
      withQuery(`/api/songs/${songId}/suggestions`, {
        purpose,
        match_time_signature: matchTimeSignature,
      }),
      { signal },
    );
  },

  possibleMatches(songId, { signal } = {}) {
    return request(`/api/songs/${songId}/possible-matches`, { signal });
  },

  rejectPossibleMatch(songId, sampleId, { signal } = {}) {
    return request(`/api/songs/${songId}/possible-matches/${sampleId}/reject`, {
      method: "POST",
      signal,
    });
  },

  possibleSongs(sampleId, { signal } = {}) {
    return request(`/api/samples/${sampleId}/possible-songs`, { signal });
  },

  update(songId, changes, { signal } = {}) {
    return request(`/api/songs/${songId}`, {
      method: "PATCH",
      body: changes,
      signal,
    });
  },

  reorder(songId, orderedIds, { signal } = {}) {
    return request(`/api/songs/${songId}/reorder`, {
      method: "POST",
      body: { ordered_ids: orderedIds },
      signal,
    });
  },

  delete(songId, { signal } = {}) {
    return request(`/api/songs/${songId}`, {
      method: "DELETE",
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

  applyMetadataToSamples(
    songId,
    {
      bpm = true,
      timeSignature = true,
      signal,
    } = {},
  ) {
    return request(
      `/api/songs/${songId}/apply-metadata-to-samples`,
      {
        method: "POST",
        body: {
          bpm,
          time_signature: timeSignature,
        },
        signal,
      },
    );
  },
};
