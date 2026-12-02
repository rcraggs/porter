export const MIN_PREVIEW_SECONDS = 0.25;

function finiteNumber(value, fallback = 0) {
  const number = Number(value);
  return Number.isFinite(number) ? number : fallback;
}

export function roundPreviewTime(value) {
  return Math.round(finiteNumber(value) * 1000) / 1000;
}

export function normalisePreviewRange({
  start,
  end,
  duration,
  minimumLength = MIN_PREVIEW_SECONDS,
}) {
  const safeDuration = Math.max(0, finiteNumber(duration));
  const safeMinimum = Math.max(0, finiteNumber(minimumLength));

  if (safeDuration === 0) return [0, 0];
  if (safeDuration <= safeMinimum) return [0, roundPreviewTime(safeDuration)];

  const maximumStart = safeDuration - safeMinimum;
  const safeStart = Math.min(
    maximumStart,
    Math.max(0, finiteNumber(start)),
  );
  const safeEnd = Math.min(
    safeDuration,
    Math.max(safeStart + safeMinimum, finiteNumber(end, safeDuration)),
  );

  return [roundPreviewTime(safeStart), roundPreviewTime(safeEnd)];
}

export function effectivePreviewRange(sample) {
  const duration = finiteNumber(sample?.duration_seconds);
  return normalisePreviewRange({
    start:
      sample?.preview_start_seconds ??
      sample?.music_start_seconds ??
      0,
    end: sample?.preview_end_seconds ?? duration,
    duration,
  });
}

export function previewDuration(sample) {
  const [start, end] = effectivePreviewRange(sample);
  return roundPreviewTime(Math.max(0, end - start));
}

export function rangesEqual(first, second, tolerance = 0.001) {
  return (
    Math.abs(first[0] - second[0]) < tolerance &&
    Math.abs(first[1] - second[1]) < tolerance
  );
}
