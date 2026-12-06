"""Synthetic CLI coverage for finite contributions whose total overflows."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "build_spiral_garden.py"


class SpiralScoreOverflowTests(unittest.TestCase):
    def test_total_score_diagnostics_and_valid_controls(self):
        huge = 10**308
        cases = [
            ("ordinary", [2, 3], [1], 8),
            ("single_int", [huge], [], huge),
            ("int_total", [huge, huge], [], None),
            ("float_total", [1e308, 1e308], [], None),
            ("mixed_anchor", [huge, huge], [0], None),
            ("negative_mixed_anchor", [-huge, -huge], [0], None),
            ("mixed_seed", [huge, huge, 0.0], [], None),
            ("cancellation", [huge, -huge, 0.0], [], 0),
            ("finite_mixed", [huge], [0], 1e308),
        ]
        for name, weights, depths, expected in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                corpus = root / "corpus"
                corpus.mkdir()
                note = corpus / "note.txt"
                note.write_text("seed anchor", encoding="utf-8")
                seeds, anchors = root / "seeds.json", root / "anchors.json"
                seeds.write_text(json.dumps([
                    {"id": f"s{i}", "token": "seed",
                     "stability_score": weight, "activation_weight": 1}
                    for i, weight in enumerate(weights)
                ]), encoding="utf-8")
                anchors.write_text(json.dumps([
                    {"id": f"a{i}", "phrase": "anchor", "depth_score": depth}
                    for i, depth in enumerate(depths)
                ]), encoding="utf-8")
                original = {p: p.read_bytes() for p in (note, seeds, anchors)}
                output = root / "graph.json"
                proc = subprocess.run(
                    [sys.executable, str(SCRIPT), str(corpus), "--seeds",
                     str(seeds), "--anchors", str(anchors), "--out", str(output)],
                    capture_output=True, text=True, timeout=15, cwd=root,
                )
                if expected is None:
                    self.assertEqual(proc.returncode, 2, proc.stderr)
                    self.assertIn("registry matches produce an overflowing total score",
                                  proc.stderr)
                    self.assertNotIn("Traceback", proc.stderr)
                    self.assertFalse(output.exists())
                else:
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    graph = json.loads(output.read_text(encoding="utf-8"))
                    self.assertEqual(graph["nodes"][0]["score"], expected)
                self.assertEqual({p: p.read_bytes() for p in original}, original)
                self.assertEqual(list(root.glob(".spiral-garden-*")), [])
