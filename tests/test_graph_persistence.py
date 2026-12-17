from __future__ import annotations

import pathlib
import tempfile
import unittest

from vidchain.vectorstores.graph import TemporalKnowledgeGraph


class GraphPersistenceTests(unittest.TestCase):
    def test_json_round_trip_preserves_entities_and_segments(self):
        graph = TemporalKnowledgeGraph()
        graph.build_from_timeline(
            [{"time": 1.5, "objects": "1 person", "audio": "hello"}],
            video_id="video-1",
        )

        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "graph.json"
            graph.save_to_disk(str(path))
            restored = TemporalKnowledgeGraph()
            self.assertTrue(restored.load_from_disk(str(path)))

        self.assertEqual([1.5], restored.get_entity_timeline("person"))
        self.assertEqual((1.5, 1.5), restored.video_segments["video-1"])

    def test_pickle_is_refused_by_default(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "legacy.pkl"
            path.write_bytes(b"not a trusted graph")
            graph = TemporalKnowledgeGraph()
            self.assertFalse(graph.load_from_disk(str(path)))


if __name__ == "__main__":
    unittest.main()
