function hasKnownTimeSignature(timeSignature) {
  return Boolean(
    timeSignature
      && timeSignature.trim().toLocaleLowerCase() !== "unknown"
  );
}

export function samplesNeedSongMetadata(song, samples) {
  const applyBpm = song?.bpm != null;
  const applyTimeSignature = hasKnownTimeSignature(song?.time_signature);

  if (!applyBpm && !applyTimeSignature) return false;

  return samples.some((sample) =>
    (applyBpm && Number(sample.bpm) !== Number(song.bpm))
    || (
      applyTimeSignature
      && sample.time_signature !== song.time_signature
    )
  );
}
