export const DEFAULT_NORMALISATION = Object.freeze({
  target_lufs: -20,
  max_gain_db: 20,
  max_true_peak_dbtp: -1,
});

export function normalisationConfig(value) {
  const target = Number(value?.target_lufs);
  const maxGain = Number(value?.max_gain_db);
  const maxPeak = Number(value?.max_true_peak_dbtp);
  return {
    target_lufs: Number.isFinite(target)
      ? target
      : DEFAULT_NORMALISATION.target_lufs,
    max_gain_db: Number.isFinite(maxGain) && maxGain >= 0
      ? maxGain
      : DEFAULT_NORMALISATION.max_gain_db,
    max_true_peak_dbtp: Number.isFinite(maxPeak)
      ? maxPeak
      : DEFAULT_NORMALISATION.max_true_peak_dbtp,
  };
}

export function normalisationGainDb(sample, config, enabled = true) {
  if (!enabled) return 0;
  const sampleLufs = Number(sample?.loudness_lufs);
  if (!Number.isFinite(sampleLufs)) return 0;

  const settings = normalisationConfig(config);
  let gainDb = Math.min(
    settings.target_lufs - sampleLufs,
    settings.max_gain_db,
  );

  const truePeak = Number(sample?.true_peak_dbtp);
  if (Number.isFinite(truePeak)) {
    gainDb = Math.min(
      gainDb,
      settings.max_true_peak_dbtp - truePeak,
    );
  }
  return gainDb;
}

export function normalisationLinearGain(sample, config, enabled = true) {
  return 10 ** (normalisationGainDb(sample, config, enabled) / 20);
}

export function applyGainSmoothly(gainNode, context, linearGain) {
  if (!gainNode || !context) return;
  const now = context.currentTime;
  const target = Number.isFinite(linearGain) ? linearGain : 1;
  gainNode.gain.cancelScheduledValues(now);
  gainNode.gain.setValueAtTime(gainNode.gain.value, now);
  gainNode.gain.linearRampToValueAtTime(target, now + 0.03);
}
