import unittest
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

from services.loader import create_clip
from services.spectrum import analyse
from services.renderer import render_clip
from services.cache import Cache
from services.visualizer import Canvas
from services.visualizer_styles import STYLES


class VisualizerTest(unittest.TestCase):
    def test_styles_render_distinct_frames(self):
        canvas = Canvas()
        self.addCleanup(canvas.close)
        frames = set()
        for style, draw in STYLES.items():
            with self.subTest(style=style):
                clip = create_clip(dict(type="visualizer", style=style, path="track.mp3",
                                        start="00:37", end="01:06"))
                self.assertEqual(clip.last, 29)
                frames_by_level = []
                for value in (0., .7):
                    canvas.set_source_rgba(0, 0, 0, 1)
                    canvas.paint()
                    samples = [value * (i % 40 - 20)/20 for i in range(1200)]
                    draw(canvas, [value]*64, .5, [(50, 60, 2, 1)], samples)
                    canvas.flush(canvas.surface)
                    frames_by_level.append(hash(canvas.buffer.raw))
                self.assertNotEqual(*frames_by_level)
                frames.add(frames_by_level[1])
        self.assertEqual(len(frames), 6)

    def test_flat_source(self):
        fields = dict(type="visualizer", path="music.mp3", start="00:14", end="00:37")
        clip = create_clip(dict(fields, style="spectrum"))
        self.assertEqual((clip.audio.path, clip.audio.start, clip.last, clip.style),
                         ("music.mp3", 14, 23, "spectrum"))
        beat = create_clip(dict(type="beat", background=fields, frecuency=dict(value=1),
                                clips=[dict(path="test.mp4", start=0, end=1)]))
        self.assertEqual((beat.last, beat.background.style), (23, "circular"))

    def test_beat_on_visualizer(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = str(folder / "fixture.mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "color=red:s=128x72:r=30:d=1", "-f", "lavfi", "-i",
                            "sine=frequency=440:d=1", "-c:v", "libx264", "-c:a", "libmp3lame",
                            path], check=True)
            clip = create_clip(dict(type="beat", background=dict(type="visualizer",
                               audio=dict(path=path, start=0.2, end=0.6)),
                               clips=[dict(path=path, start=0, end=0.2)],
                               frecuency=dict(value=0.4), duration=0.2))
            self.assertAlmostEqual(clip.last, 0.4)
            cache = Cache(folder)
            render_clip(cache, folder, clip)
            self.assertTrue((folder / "source.mp4").is_file())
            self.assertTrue((folder / "fx.mp4").is_file())
            clip.seed += 1
            with patch("services.visualizer.write_movie", side_effect=AssertionError):
                render_clip(cache, folder, clip)

    def test_explicit_audio(self):
        clip = create_clip({"type": "visualizer", "audio": {
            "path": "/music/test.mp3", "start": "00:10", "end": "00:24"}})
        self.assertEqual(clip.audio.start, 10)
        self.assertEqual(clip.audio.duration, 14)
        self.assertEqual(clip.last, 14)

    def test_audio_only(self):
        clip = create_clip({"type": "visualizer", "last": "00:00.20"})
        profiles = []
        for freq in (90, 6000):
            frames = list(analyse(["-f", "lavfi", "-i", f"sine=f={freq}:d=0.2"], clip.last))
            self.assertEqual(len(frames), 6)
            profiles.append(frames[3])
        self.assertGreater(max(profiles[0][:19]), max(profiles[1][:19]))
        self.assertGreater(max(profiles[1][42:]), max(profiles[0][42:]))
