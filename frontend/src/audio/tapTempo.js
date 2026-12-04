const MAX_INTERVALS = 7;

export function calculateTapBpm(intervals) {
  const recent = intervals
    .filter((interval) => Number.isFinite(interval) && interval > 0)
    .slice(-MAX_INTERVALS);
  if (recent.length === 0) return null;
  const sorted = [...recent].sort((first, second) => first - second);
  const middle = Math.floor(sorted.length / 2);
  const median = sorted.length % 2
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
  return 60000 / median;
}

export function closestBpmOption(bpm, options) {
  const values = options
    .map((option) => Number(option.value ?? option))
    .filter(Number.isFinite);
  if (!values.length || !Number.isFinite(bpm)) return null;
  return values.reduce((closest, value) =>
    Math.abs(value - bpm) < Math.abs(closest - bpm)
      ? value
      : closest
  );
}
