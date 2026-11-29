import {
  Alert,
  Badge,
  Button,
  Center,
  Container,
  Group,
  Loader,
  Paper,
  Stack,
  Text,
  Title,
} from "@mantine/core";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import SampleCard from "../components/SampleCard";
import StatusIndicator from "../components/StatusIndicator";

function songStatus(song) {
  return (
    song?.tags?.find((tag) => tag.category === "Song Status")?.name ?? null
  );
}

export default function SongPage() {
  const { songId } = useParams();
  const navigate = useNavigate();
  const numericSongId = Number(songId);
  const [samples, setSamples] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [playingSample, setPlayingSample] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const audioRef = useRef(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadSamples() {
      try {
        const response = await fetch("/samples", { signal: controller.signal });
        if (!response.ok) {
          throw new Error(`Failed to load samples (${response.status})`);
        }
        setSamples(await response.json());
      } catch (err) {
        if (err.name !== "AbortError") setError(err.message);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    loadSamples();
    return () => controller.abort();
  }, []);

  const songSamples = useMemo(
    () => samples.filter((sample) => sample.song?.id === numericSongId),
    [samples, numericSongId]
  );

  const song = songSamples[0]?.song ?? null;

  function handlePlay(sample) {
    const audio = audioRef.current;
    if (!audio) return;

    if (playingSample?.id === sample.id) {
      if (audio.paused) {
        audio.play().catch((err) => setError(`Audio playback failed: ${err.message}`));
      } else {
        audio.pause();
      }
      return;
    }

    setPlayingSample(sample);
    setIsPlaying(false);
    audio.src = sample.audio_url;
    audio.load();
    audio.play().catch((err) => setError(`Audio playback failed: ${err.message}`));
  }

  if (loading) {
    return (
      <Center py="xl">
        <Stack align="center">
          <Loader />
          <Text c="dimmed">Loading song…</Text>
        </Stack>
      </Center>
    );
  }

  if (!song) {
    return (
      <Container size="sm" py="xl">
        <Stack>
          <Button variant="subtle" onClick={() => navigate(-1)}>← Back</Button>
          <Alert color="red" title="Song not found">
            No samples were found for song {songId}.
          </Alert>
        </Stack>
      </Container>
    );
  }

  return (
    <Container component="main" size="sm" py={{ base: "md", sm: "xl" }}>
      <Stack gap="lg">
        <Group justify="space-between" align="center">
          <Button variant="subtle" onClick={() => navigate(-1)}>← Back</Button>
          <Badge variant="light">{songSamples.length} samples</Badge>
        </Group>

        {error && (
          <Alert color="red" title="Something went wrong" withCloseButton onClose={() => setError(null)}>
            {error}
          </Alert>
        )}

        <Paper withBorder radius="lg" p={{ base: "sm", sm: "md" }}>
          <Stack gap="xs">
            <Group gap="xs" wrap="nowrap">
              <StatusIndicator status={songStatus(song)} />
              <Title order={1} size="h2">{song.title}</Title>
            </Group>
            <Group gap="xs">
              <Text size="sm" c="dimmed">
                {song.bpm != null ? `${Math.round(song.bpm)} BPM` : "No song BPM"}
              </Text>
              {song.created_at && (
                <>
                  <Text size="sm" c="dimmed">•</Text>
                  <Text size="sm" c="dimmed">
                    {new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(new Date(song.created_at))}
                  </Text>
                </>
              )}
            </Group>
            {song.notes && <Text>{song.notes}</Text>}
          </Stack>
        </Paper>

        <Stack gap="xs">
          <Title order={2} size="h4">Samples</Title>
          {songSamples.map((sample) => (
            <SampleCard
              key={sample.id}
              sample={sample}
              onPlay={handlePlay}
              onOpen={() => {}}
              isPlaying={playingSample?.id === sample.id && isPlaying}
            />
          ))}
        </Stack>

        <audio
          ref={audioRef}
          onPlay={() => setIsPlaying(true)}
          onPause={() => setIsPlaying(false)}
          onEnded={() => {
            setIsPlaying(false);
            setPlayingSample(null);
          }}
        />
      </Stack>
    </Container>
  );
}
