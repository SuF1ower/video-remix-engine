"""Run: python -m unittest discover -s tests -v  (needs ffmpeg, ffprobe and node on PATH)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from engine import load_rules, render_manifest, validate  # noqa: E402


def base(**extra):
    data = dict(style="bold", captions=[], overlays=[], sounds=[])
    data.update(extra)
    return data


class Schema(unittest.TestCase):
    def test_minimal_ok(self):
        validate(base(captions=[dict(start=0, end=1, text="你好世界", accent="世界")]), 3)

    def test_caption_accent_must_be_substring(self):
        with self.assertRaisesRegex(ValueError, "accent"):
            validate(base(captions=[dict(start=0, end=1, text="你好世界", accent="再见")]), 3)

    def test_timing_outside_video(self):
        with self.assertRaisesRegex(ValueError, "start"):
            validate(base(sounds=[dict(kind="pop", start=5, db=-12)]), 3)

    def test_overlay_dimensions_even(self):
        bad = dict(kind="price", text="9.9", start=0, end=1, x=540, y=900, w=301, h=200)
        with self.assertRaisesRegex(ValueError, "w/h"):
            validate(base(overlays=[bad]), 3)

    def test_unknown_sound(self):
        with self.assertRaisesRegex(ValueError, "sound kind"):
            validate(base(sounds=[dict(kind="laser", start=0, db=-12)]), 3)

    def test_rules_block_copy_across_captions(self):
        rules = load_rules(["qianchuan"])
        caps = [dict(start=0, end=1, text="全网最"), dict(start=1, end=2, text="低价格")]
        with self.assertRaisesRegex(ValueError, "banned copy"):
            validate(base(captions=caps), 3, rules)
        validate(base(captions=caps), 3)  # no rules -> allowed


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("node")
                     and (ROOT / "node_modules").is_dir(), "ffmpeg/node/npm ci required")
class Render(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                            "testsrc2=s=1280x720:r=25:d=3", "-f", "lavfi", "-i",
                            "sine=frequency=500:sample_rate=44100:duration=3",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                            "-shortest", str(folder / "in.mp4")], check=True)
            manifest = folder / "m.json"
            manifest.write_text(json.dumps(base(
                segments=[dict(source="in.mp4", start=0, end=3)],
                captions=[dict(start=0, end=1.5, text="测试字幕", accent="字幕",
                               effect="bounce")],
                overlays=[dict(kind="price", text="9.9", start=0.2, end=1.8, x=540, y=1180,
                               w=600, h=220, motion="pulse")],
                sounds=[dict(kind="ding", start=0.2, db=-12)],
                preview=[1.0])), encoding="utf-8")
            result = render_manifest(manifest, folder / "out.mp4")
            self.assertEqual((result["width"], result["height"]), (1080, 1920))
            self.assertEqual(result["r_frame_rate"], "30/1")
            self.assertAlmostEqual(result["duration"], 3, delta=0.05)
            self.assertLessEqual(abs(result["lufs"] + 16), 1)
            self.assertTrue(Path(result["previews"][0]).is_file())


if __name__ == "__main__":
    unittest.main()
