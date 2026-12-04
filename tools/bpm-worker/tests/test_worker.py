import hashlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import worker  # noqa: E402


class FakeMeter:
    def __init__(self, sample_rate, value=-20.0):
        self.sample_rate = sample_rate
        self.value = value

    def integrated_loudness(self, audio):
        return self.value


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(__file__).resolve().parent / ".fixtures"
        self.directory.mkdir(exist_ok=True)

    def tearDown(self):
        for path in self.directory.glob("*"):
            path.unlink()
        self.directory.rmdir()

    def pcm(self, name, audio, sample_rate=100):
        path = self.directory / name
        sf.write(path, audio, sample_rate, subtype="FLOAT")
        return path

    @staticmethod
    def tracker(_audio, _sample_rate):
        return np.array([0.0, 0.5, 1.0]), np.array([])

    def test_mono_and_stereo_preserve_channel_shapes_for_loudness(self):
        mono = self.pcm("mono.wav", np.full(100, 0.1))
        stereo_audio = np.column_stack(
            (np.linspace(0.05, 0.1, 100), np.linspace(-0.05, -0.1, 100))
        )
        stereo = self.pcm("stereo.wav", stereo_audio)
        seen_shapes = []

        def meter_factory(_sample_rate):
            class Meter:
                def integrated_loudness(self, audio):
                    seen_shapes.append(audio.shape)
                    return -21.5

            return Meter()

        with patch.object(worker, "_run_bpm_analysis", return_value=(120.0, 0.9)):
            results = worker.analyse_bpm_batch(
                [
                    {"path": str(mono)},
                    {"path": str(stereo)},
                ],
                analyser=worker.analyse_audio,
            )
            worker.analyse_audio(
                {"path": str(mono)}, meter_factory=meter_factory
            )
            worker.analyse_audio(
                {"path": str(stereo)}, meter_factory=meter_factory
            )
        self.assertEqual(seen_shapes, [(100,), (100, 2)])
        self.assertEqual(len(results), 2)

    def test_effective_ranges_use_deterministic_rounding(self):
        audio = np.arange(20, dtype=np.float32)
        full = worker._extract_range(audio, 10, 0, 2)
        preview = worker._extract_range(audio, 10, 0.25, 0.65)
        np.testing.assert_array_equal(full, audio)
        np.testing.assert_array_equal(preview, audio[2:6])

    def test_invalid_ranges_are_rejected(self):
        audio = np.ones(100, dtype=np.float32)
        for start, end in [(-0.1, 0.5), (0.5, 0.5), (0.0, 1.2)]:
            with self.subTest(start=start, end=end):
                with self.assertRaises(ValueError):
                    worker._extract_range(audio, 100, start, end)

    def test_missing_end_uses_decoded_audio_duration(self):
        audio = np.ones(150, dtype=np.float32)

        extracted = worker._extract_range(audio, 100, 0, None)

        self.assertEqual(len(extracted), 150)

    def test_explicit_end_beyond_decoded_duration_is_rejected(self):
        audio = np.ones(150, dtype=np.float32)

        with self.assertRaisesRegex(ValueError, "exceeds the audio duration"):
            worker._extract_range(audio, 100, 0, 1.55)

    def test_valid_explicit_range_only_returns_requested_frames(self):
        audio = np.arange(200, dtype=np.float32)

        extracted = worker._extract_range(audio, 100, 0.5, 1.5)

        np.testing.assert_array_equal(extracted, audio[50:150])

    def test_silence_and_too_short_material_are_loudness_failures(self):
        silence = self.pcm("silence.wav", np.zeros(1000))
        short = self.pcm("short.wav", np.full(10, 0.1))
        with patch.object(worker, "_run_bpm_analysis", return_value=(120.0, 0.9)):
            silent_result = worker.analyse_audio({"path": str(silence)})
            short_result = worker.analyse_audio({"path": str(short)})
        self.assertIsNone(silent_result["loudness_lufs"])
        self.assertIsNotNone(silent_result["loudness_analysis_error"])
        self.assertIsNone(short_result["loudness_lufs"])
        self.assertIsNotNone(short_result["loudness_analysis_error"])

    def test_bpm_and_loudness_fail_independently(self):
        path = self.pcm("partial.wav", np.full(100, 0.1))
        with patch.object(
            worker, "_run_bpm_analysis", side_effect=ValueError("no beats")
        ):
            bpm_failed = worker.analyse_audio(
                {"path": str(path)}, meter_factory=FakeMeter
            )
        self.assertIsNone(bpm_failed["bpm"])
        self.assertEqual(bpm_failed["loudness_lufs"], -20.0)

        with patch.object(worker, "_run_bpm_analysis", return_value=(90.0, 0.8)):
            loudness_failed = worker.analyse_audio(
                {"path": str(path)},
                meter_factory=lambda _rate: FakeMeter(_rate, value=float("nan")),
            )
        self.assertEqual(loudness_failed["bpm"], 90.0)
        self.assertIsNone(loudness_failed["loudness_lufs"])

    def test_batch_range_and_source_integrity(self):
        path = self.pcm("source.wav", np.full(1000, 0.1))
        digest_before = hashlib.sha256(path.read_bytes()).digest()
        with patch.object(worker, "_run_bpm_analysis", return_value=(120.0, 0.9)):
            results = worker.analyse_bpm_batch(
                [
                    {"path": str(path), "start_seconds": 0, "end_seconds": 2},
                    {"path": str(path), "start_seconds": 2, "end_seconds": 10},
                ],
                analyser=lambda item: worker.analyse_audio(
                    item,
                    meter_factory=FakeMeter,
                ),
            )
        self.assertEqual([row["loudness_lufs"] for row in results], [-20, -20])
        self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), digest_before)


if __name__ == "__main__":
    unittest.main()
