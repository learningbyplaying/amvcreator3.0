import io
import json
import subprocess
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from domain import Clip, Project, Section
from services.ffmpeg import encode
from services.loader import create_clip, load_project
from services.renderer import render


class RenderTest(unittest.TestCase):
    def test_fragment(self):
        clip = Clip("file", "07:36.50", "07:49")
        self.assertEqual(clip.last, 12.5)
        with self.assertRaises(ValueError):
            Clip("file", 0, 1, last=0)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def build(self):
        log = io.StringIO()
        with redirect_stdout(log):
            render(self.project, self.folder, self.folder / "all_sections.mp4")
        return [Path(line).name for line in log.getvalue().splitlines()
                if line.startswith("RENDER ")]

    def fixture(self):
        source = self.folder / "fixture.mp4"
        subprocess.run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=128x72:r=30",
            "-f", "lavfi", "-i", "sine=frequency=440", "-t", "3",
            "-c:v", "libx264", "-c:a", "libmp3lame", str(source)
        ], check=True)
        return source

    def test_five_workers_and_duplicate(self):
        source = str(self.fixture())
        clips = [Clip(source, i / 2, (i + 1) / 2, str(i)) for i in range(5)]
        clips.append(clips[0])
        self.project = Project("test", [Section("first", clips, None)], None)
        barrier = threading.Barrier(5, timeout=15)
        second_done = threading.Event()

        def parallel_encode(args, output, playlist):
            if args[0] == "-ss":
                barrier.wait()
                if args[1] == "0.0":
                    self.assertTrue(second_done.wait(15))
            encode(args, output, playlist)
            if args[:2] == ["-ss", "0.5"]:
                second_done.set()

        with patch("services.cache.encode", side_effect=parallel_encode):
            self.assertEqual(len(self.build()), 12)
        directory = self.folder / "sections/1_first/clips"
        keys = json.loads((directory / "signature.json").read_text())["items"]
        expected = [json.loads((directory / f"{n}_{clip.name}/fx.signature.json").read_text())["signature"]
                    for n, clip in enumerate(clips, 1)]
        self.assertEqual(keys, expected)
        self.assertEqual(keys[0], keys[-1])
        self.assertEqual(self.build(), [])

    def test_beat_frames(self):
        source = self.folder / "colors.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "color=black:s=128x72:r=30:d=7[b];color=white:s=128x72:r=30:d=1[w];"
                        "color=gray:s=128x72:r=30:d=1[g];[b][w][g]concat=n=3:v=1:a=0",
                        str(source)], check=True)
        def part(start, end):
            return dict(path=str(source), start=start, end=end)

        beat = create_clip(dict(type="beat", scale=1, background=part(0, 7), clips=[part(7, 8), part(8, 9)],
                                frecuency=dict(start="00:00.20", value="00:00.50"), duration=0.1))
        self.project = Project("test", [Section("first", [beat], None)], None)
        self.build()
        previews = self.folder / "sections/1_first/clips/1_clip/beats"
        for name in ("01_beat", "02_beat"):
            for output in ("source.mp4", "fx.mp4"):
                self.assertTrue((previews / name / output).is_file())
        self.assertEqual(self.build(), [])
        pixels = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(self.folder / "all_sections.mp4"),
            "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "gray", "-"])
        self.assertEqual(len(pixels), 210)
        for n, value in enumerate(pixels):
            expected = (255 if n // 15 % 2 == 0 else 128) if 6 <= n % 15 < 9 else 0
            self.assertAlmostEqual(value, expected, delta=5, msg=f"frame {n}")
        beat.scale = 0.32
        self.assertEqual(self.build(), ["fx.mp4", "combined.mp4", "all_sections.mp4"])
        frames = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(self.folder / "all_sections.mp4"),
            "-vf", "select=eq(n\\,6)+eq(n\\,7)+eq(n\\,21)", "-fps_mode", "passthrough",
            "-f", "rawvideo", "-pix_fmt", "gray", "-"])
        size = 128 * 72
        masks = [{i for i, pixel in enumerate(frames[j:j+size]) if pixel > 60}
                 for j in range(0, len(frames), size)]
        self.assertEqual(len(masks), 3)
        self.assertEqual(masks[0], masks[1])
        self.assertNotEqual(masks[0], masks[2])
        for mask in masks:
            self.assertTrue(0.08 < len(mask) / size < 0.12)

        # A two-second white/gray insert must show both halves in one second.
        fitted = create_clip(dict(type="beat", scale=1, playback="fit",
                                  background=part(0, 2), clips=[part(7, 9)],
                                  frecuency=dict(start=0, value=2), duration=1))
        self.project.sections[0].clips = [fitted]
        self.build()
        self.assertFalse((previews / "02_beat").exists())
        self.assertTrue((previews / "01_beat/fx.mp4").is_file())
        pixels = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(self.folder / "all_sections.mp4"),
            "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "gray", "-"])
        for n, value in [(7, 255), (22, 128), (35, 0)]:
            self.assertAlmostEqual(pixels[n], value, delta=5)

        # The same insert spans the cut from black to gray at t=1.
        self.project.sections[0].clips = [create_clip(dict(
            type="beat", scale=1, background=[part(0, 1), part(8, 9)],
            clips=[part(7, 8)], frecuency=dict(start=0.5, value=2), duration=1))]
        self.build()
        pixels = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(self.folder / "all_sections.mp4"),
            "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "gray", "-"])
        self.assertEqual(len(pixels), 60)
        for n, value in [(7, 0), (29, 255), (30, 255), (52, 128)]:
            self.assertAlmostEqual(pixels[n], value, delta=5)

    def test_transitions(self):
        source = self.folder / "layers.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "color=black:s=128x72:r=30:d=2[b];color=white:s=128x72:r=30:d=1[w];"
                        "[b][w]concat=n=2:v=1:a=0", str(source)], check=True)
        path = self.folder / "layers.yml"
        path.write_text(f"""
name: layers
sections:
  - name: old
    disabled: true
  - name: new
    disabled: false
    clips:
      - {{path: {source}, start: 0, end: 2, options: {{set_opacity: 0.6}}}}
      - path: {source}
        start: 2
        end: 3
        options: {{set_start: 0.5, set_opacity: 0.4, fadein: 0.2, fadeout: 0.2}}
""")
        self.project = load_project(path)
        self.assertEqual(len(self.project.sections), 1)
        self.build()
        pixels = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(self.folder / "all_sections.mp4"),
            "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "gray", "-"])
        self.assertEqual(len(pixels), 60)
        for n, value in [(10, 0), (18, 51), (30, 102), (42, 51), (50, 0)]:
            self.assertAlmostEqual(pixels[n], value, delta=6, msg=f"frame {n}")
        self.project.sections[0].clips[1].options["set_opacity"] = 0.7
        self.assertEqual(self.build(), ["combined.mp4", "all_sections.mp4"])

    def test_cleanup_after_cached_render(self):
        source = str(self.fixture())
        clip = Clip(source, 0, 1, "old")
        section = Section("active", [clip], None)
        other = Section("other", [clip], None)
        self.project = Project("test", [section, other], None)
        self.build()
        root = self.folder / "sections"
        old = root / "1_active/clips/1_old"
        other_dir = root / "2_other"
        note = old / "notes.txt"
        note.write_text("keep")
        link = root / "9_link"
        link.symlink_to(root / "1_active", target_is_directory=True)
        clip.name = "new"
        self.project.sections.pop()
        with patch("services.cache.encode", side_effect=RuntimeError("failed")):
            with self.assertRaises(RuntimeError):
                self.build()
        self.assertTrue(other_dir.exists())
        self.assertTrue((old / "fx.mp4").exists())
        self.assertEqual(self.build(), ["all_sections.mp4"])
        self.assertFalse(other_dir.exists())
        self.assertEqual(list(old.iterdir()), [note])
        self.assertTrue(link.is_symlink())
        self.assertTrue((root / "1_active/clips/1_new/fx.mp4").exists())
        self.project.sections.append(other)
        self.assertEqual(self.build(), [])
        self.assertTrue((other_dir / "combined.mp4").exists())
        self.project.sections.pop()
        self.assertEqual(self.build(), [])
        self.assertFalse(other_dir.exists())

    def test_manual_beat_timing(self):
        source = str(self.fixture())
        part = dict(path=source, start=0, end=1)
        beat = create_clip(dict(type="beat", background=part, playback="fit",
                                clips=[dict(part, set_start="0.1", last="0.8", x=0),
                                       dict(part, set_start="0.6", last="0.3", x=1)]))
        self.assertEqual(list(beat.flashes()), [(0, 3, 27), (1, 18, 27)])
        self.project = Project("test", [Section("manual", [beat], None)], None)
        self.build()
        self.assertEqual(self.build(), [])
        beat.clips[0].x = .2
        self.assertEqual(self.build(), ["fx.mp4", "combined.mp4", "all_sections.mp4"])

    def test_incremental_render(self):
        source = self.fixture()
        path = self.folder / "test.yml"
        path.write_text(f"""
name: test
sections:
  - name: first
    audio: {{path: {source}, start: 0, end: 3}}
    clips:
      - {{name: A, path: {source}, start: 0, end: 1}}
      - {{name: B, path: {source}, start: 1, end: 2}}
""")
        self.project = load_project(path)
        section = self.project.sections[0]
        self.assertEqual(len(self.build()), 7)
        info = self.folder / "sections/1_first/combined.signature.json"
        self.assertEqual(json.loads(info.read_text())["stats"]["video_missing_seconds"], 1)
        with patch("subprocess.run", side_effect=AssertionError("unexpected external process")):
            self.assertEqual(self.build(), [])
        montage = ["combined.mp4", "all_sections.mp4"]
        section.clips.reverse()
        self.assertEqual(self.build(), montage)
        section.clips[0].last = 1.5
        self.assertEqual(self.build(), ["fx.mp4", *montage])
        section.audio.end = 2.5
        self.assertEqual(self.build(), ["audio.mp3", *montage])
        self.assertEqual(json.loads(info.read_text())["stats"]["video_missing_seconds"], 0)
