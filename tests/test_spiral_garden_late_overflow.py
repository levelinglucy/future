"""A late score error must not publish the successfully scanned prefix."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "build_spiral_garden.py"


class LateOverflowTests(unittest.TestCase):
    def test_late_overflow_does_not_publish_prefix(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            corpus = root / "corpus"
            corpus.mkdir()
            first = corpus / "00-valid.txt"
            last = corpus / "99-overflow.txt"
            first.write_text("ordinary", encoding="utf-8")
            last.write_text("huge anchor", encoding="utf-8")
            seeds = root / "seeds.json"
            anchors = root / "anchors.json"
            seeds.write_text(json.dumps([
                {"id": "valid", "token": "ordinary",
                 "stability_score": 2, "activation_weight": 1},
                *[{"id": f"huge{i}", "token": "huge",
                   "stability_score": 10**308, "activation_weight": 1}
                  for i in range(2)],
            ]), encoding="utf-8")
            anchors.write_text(json.dumps([
                {"id": "zero", "phrase": "anchor", "depth_score": 0}
            ]), encoding="utf-8")

            output = root / "graph.json"
            command = [sys.executable, str(SCRIPT), str(corpus),
                       "--seeds", str(seeds), "--anchors", str(anchors),
                       "--out", str(output)]

            # Establish the prefix is independently publishable, then
            # recreate the late failing input with no existing output.
            failing_bytes = last.read_bytes()
            last.unlink()
            control = subprocess.run(command, cwd=root, capture_output=True,
                                     text=True, timeout=15)
            self.assertEqual(control.returncode, 0, control.stderr)
            graph = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(len(graph["nodes"]), 1)
            self.assertEqual(graph["nodes"][0]["location"], first.name)
            self.assertEqual(graph["nodes"][0]["score"], 2)
            output.unlink()
            last.write_bytes(failing_bytes)

            originals = {p: p.read_bytes() for p in (first, last, seeds, anchors)}
            failed = subprocess.run(command, cwd=root, capture_output=True,
                                    text=True, timeout=15)
            self.assertEqual(failed.returncode, 2, failed.stderr)
            self.assertIn("registry matches produce an overflowing total score",
                          failed.stderr)
            self.assertNotIn("Traceback", failed.stderr)
            self.assertFalse(output.exists())
            self.assertEqual({p: p.read_bytes() for p in originals}, originals)
            self.assertEqual(list(root.glob(".spiral-garden-*")), [])
