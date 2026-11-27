import "./SampleCard.css";

export default function SampleCard({
  sample,
  onPlay,
  isPlaying = false,
}) {
  const tags = [
    ...(sample.purpose ?? []),
    ...(sample.content ?? []),
    ...(sample.variant ?? []),
    ...(sample.version ? [sample.version] : []),
  ];

  return (
    <article className="sample-card">
      <button
        type="button"
        className={`sample-play ${isPlaying ? "playing" : ""}`}
        onClick={() => onPlay(sample)}
        aria-label={`${isPlaying ? "Pause" : "Play"} ${sample.filename}`}
      >
        {isPlaying ? "❚❚" : "▶"}
      </button>

      <div className="sample-card-body">
        <div className="sample-card-header">
          <h2>{sample.filename}</h2>

          <span
            className={
              sample.song
                ? "sample-status assigned"
                : "sample-status unassigned"
            }
          >
            {sample.song?.title ?? "Unassigned"}
          </span>
        </div>

        <div className="sample-meta">
          <span>
            {sample.bpm != null
              ? `${Math.round(sample.bpm)} BPM`
              : "— BPM"}
          </span>

          <span>
            {sample.time_signature ?? "—"}
          </span>
        </div>

        {tags.length > 0 && (
          <div className="sample-tags">
            {tags.map((tag, index) => (
              <span
                className="sample-tag"
                key={`${tag}-${index}`}
              >
                {tag}
              </span>
            ))}
          </div>
        )}
      </div>
    </article>
  );
}