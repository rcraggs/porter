import { useEffect, useRef, useState } from "react";
import SampleCard from "../components/SampleCard";

export default function SamplesPage() {
  const [samples, setSamples] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [playingSample, setPlayingSample] = useState(null);

  const audioRef = useRef(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadSamples() {
      try {
        const response = await fetch("/samples", {
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error(
            `Failed to load samples (${response.status})`
          );
        }

        const data = await response.json();
        setSamples(data);
      } catch (err) {
        if (err.name !== "AbortError") {
          setError(err.message);
        }
      } finally {
        setLoading(false);
      }
    }

    loadSamples();

    return () => controller.abort();
  }, []);

  function handlePlay(sample) {
    const audio = audioRef.current;

    if (!audio) {
      return;
    }

    if (playingSample?.id === sample.id) {
      if (audio.paused) {
        audio.play();
      } else {
        audio.pause();
      }

      return;
    }

    setPlayingSample(sample);

    audio.src = sample.audio_url;
    audio.load();

    audio.play().catch((err) => {
      console.error("Audio playback failed:", err);
    });
  }

  if (loading) {
    return <main>Loading samples...</main>;
  }

  if (error) {
    return (
      <main>
        Unable to load samples: {error}
      </main>
    );
  }

  return (
    <main>
      <h1>Samples</h1>

      <div className="samples-list">
        {samples.map((sample) => (
          <SampleCard
            key={sample.id}
            sample={sample}
            onPlay={handlePlay}
            isPlaying={
              playingSample?.id === sample.id
            }
          />
        ))}
      </div>

      <audio
        ref={audioRef}
        onEnded={() => setPlayingSample(null)}
        onPause={() => {
          if (
            audioRef.current
            && audioRef.current.ended
          ) {
            setPlayingSample(null);
          }
        }}
      />
    </main>
  );
}