export function isSampleReviewed(sample) {
  return sample?.reviewed ?? sample?.triaged_at != null;
}
