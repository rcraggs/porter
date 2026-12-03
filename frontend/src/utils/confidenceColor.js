function numericConfidence(confidence) {
  if (confidence == null) return null;

  const value = Number(confidence);

  return Number.isFinite(value) ? value : null;
}

function numericConfidence(confidence) {
  if (confidence == null) return null;

  const value = Number(confidence);

  return Number.isFinite(value) ? value : null;
}

export function beatConfidenceColor(confidence) {
  const value = numericConfidence(confidence);

  if (value == null) return undefined;
  if (value < 1.5) return "red.7";
  if (value < 2.25) return "orange.7";

  return "yellow.7";
}

export function timeSignatureConfidenceColor(confidence) {
  const value = numericConfidence(confidence);

  if (value == null) return undefined;
  if (value < 0.10) return "red.7";
  if (value < 0.25) return "orange.7";

  return "yellow.7";
}
