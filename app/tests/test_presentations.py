from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from services.beat import render_beat
from services.cache import Cache
from services.loader import create_clip
from services.presentations import STYLES
from services.presentations.model import Event


class PresentationTests(unittest.TestCase):
    def setUp(self):
        source = dict(path="sample.mp4", start=0, end=1)
        self.data = dict(type="beat", background=source,
                         clips=[dict(source, set_start=i/5) for i in range(4)])

    def test_default_and_validation(self):
        self.assertEqual(create_clip(self.data).presentation, "static")
        with self.assertRaisesRegex(ValueError, "presentation"):
            create_clip(dict(self.data, presentation="missing"))

    def test_duration_preserves_starts_and_clips_at_end(self):
        self.data["clips"][0]["last"] = .1
        original = list(create_clip(self.data).flashes())
        self.assertEqual(original[0], (0, 0, 3))
        beat = create_clip(dict(self.data, presentation="rain", duration=.6))
        self.assertEqual(list(beat.flashes()), [
            (0, 0, 18), (1, 6, 24), (2, 12, 30), (3, 18, 30)])
        with self.assertRaisesRegex(ValueError, "duration"):
            create_clip(dict(self.data, duration=0))
        repeated = create_clip(dict(self.data, frecuency={"value": .25}))
        self.assertEqual(repeated.duration, .1)

    def test_steps_and_random_seed(self):
        events = [Event(i, 6*i, 30, 42, .36) for i in range(5)]
        steps = list(map(STYLES["stairs"], events))
        self.assertEqual(steps[0], steps[4])
        self.assertTrue(all(a.x < b.x for a,b in zip(steps, steps[1:4])))
        self.assertEqual(list(map(STYLES["random"], events)),
                         list(map(STYLES["random"], events)))

    def test_render_all_styles(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "sample.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=s=320x180:r=30:d=1", str(source)], check=True)
            self.data["background"]["path"] = str(source)
            for i, part in enumerate(self.data["clips"], 1):
                part["path"] = str(source)
                folder = root / "beats" / f"{i:02d}_beat"
                folder.mkdir(parents=True)
                (folder / "fx.mp4").hardlink_to(source)
            keys = set()
            cache = Cache(root)
            for style in STYLES:
                with self.subTest(style=style):
                    beat = create_clip(dict(self.data, presentation=style))
                    output, key = render_beat(cache, root, beat, source, "sample")
                    self.assertNotIn(key, keys)
                    keys.add(key)
                    frames = subprocess.check_output([
                        "ffprobe", "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=nb_frames", "-of", "csv=p=0", str(output)])
                    self.assertEqual(int(frames), 30)

            repeated = create_clip(dict(self.data, clips=[self.data["background"]],
                                        presentation="random", frecuency={"value": .25}))
            self.assertEqual(len(list(repeated.flashes())), 4)
            output, key = render_beat(cache, root, repeated, source, "sample")
            self.assertTrue(output.is_file())
            self.assertNotIn(key, keys)
