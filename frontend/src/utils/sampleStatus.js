export const HIDDEN_SAMPLE_STATUSES = new Set(["Hidden", "Redundant"]);

export function sampleStatus(sample) {
  return (sample.tags ?? []).find(
    (tag) => tag.category === "Sample Status"
  )?.name ?? null;
}

export function isHiddenSongSample(sample) {
  return HIDDEN_SAMPLE_STATUSES.has(sampleStatus(sample));
}

export function splitVisibleSongSamples(samples) {
  return samples.reduce(
    (result, sample) => {
      result[
        isHiddenSongSample(sample) ? "hidden" : "visible"
      ].push(sample);
      return result;
    },
    { visible: [], hidden: [] },
  );
}
