import { request } from "./api";

export const samplesRepository = {
  list({ signal } = {}) {
    return request("/api/samples", { signal });
  },

  update(sampleId, changes, { signal } = {}) {
    return request(`/api/samples/${sampleId}`, {
      method: "PATCH",
      body: changes,
      signal,
    });
  },

  inheritSongMetadata(
    sampleId,
    {
      bpm = true,
      timeSignature = true,
      signal,
    } = {},
  ) {
    return request(
      `/api/samples/${sampleId}/inherit-song-metadata`,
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

  updateTags(sampleId, categoryId, tagIds, { signal } = {}) {
    return request(`/api/samples/${sampleId}/tags/${categoryId}`, {
      method: "PUT",
      body: { tag_ids: tagIds },
      signal,
    });
  },

  assignToSong(sampleId, songId, { signal } = {}) {
    return request(`/api/samples/${sampleId}/song`, {
      method: "PATCH",
      body: { song_id: songId },
      signal,
    });
  },

  review(sampleId, { signal } = {}) {
    return request(`/api/samples/${sampleId}/review`, {
      method: "POST",
      signal,
    });
  },

  confirmBpm(sampleId, { signal } = {}) {
    return request(`/api/samples/${sampleId}/confirm-bpm`, {
      method: "POST",
      signal,
    });
  },

  reanalyse(sampleId, { signal } = {}) {
    return request(`/api/samples/${sampleId}/reanalyse`, {
      method: "POST",
      signal,
    });
  },

  reanalyseAll({ signal } = {}) {
    return request("/api/samples/reanalyse", {
      method: "POST",
      signal,
    });
  },

  moveToInbox(sampleId, { signal } = {}) {
    return request(`/api/samples/${sampleId}/triage/inbox`, {
      method: "POST",
      signal,
    });
  },

  leaveUnassigned(sampleId, { signal } = {}) {
    return request(`/api/samples/${sampleId}/triage/unassigned`, {
      method: "POST",
      signal,
    });
  },

  duplicate(sampleId, { signal } = {}) {
    return request(`/api/samples/${sampleId}/duplicate`, {
      method: "POST",
      signal,
    });
  },

  delete(sampleId, { signal } = {}) {
    return request(`/api/samples/${sampleId}`, {
      method: "DELETE",
      signal,
    });
  },

  audioUrl(sampleOrId) {
    const sample = typeof sampleOrId === "object" ? sampleOrId : null;
    const sampleId = sample?.id ?? sampleOrId;
    const version = sample?.audio_version;
    const path = `/api/samples/${sampleId}/audio`;
    return version
      ? `${path}?v=${encodeURIComponent(version)}`
      : path;
  },
};
