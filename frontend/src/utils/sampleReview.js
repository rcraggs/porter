export function isSampleReviewed(sample) {
  return sample?.reviewed ?? sample?.triaged_at != null;
}

export function reanalyseSampleOnClose(sample, reanalyse) {
  if (!sample || sample.loudness_lufs != null) return false;
  void reanalyse(sample.id);
  return true;
}
