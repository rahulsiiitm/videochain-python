from __future__ import annotations

import importlib.util
import pathlib
import sys
import types
import unittest
from unittest.mock import Mock


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_tracker_node():
    base_name = "vidchain.nodes.base"
    processor_name = "vidchain.processors.tracker"
    previous = {name: sys.modules.get(name) for name in (base_name, processor_name)}
    try:
        base_module = types.ModuleType(base_name)
        base_module.BaseNode = object
        processor_module = types.ModuleType(processor_name)
        processor_module.TemporalTracker = type("TemporalTracker", (), {})
        sys.modules[base_name] = base_module
        sys.modules[processor_name] = processor_module

        spec = importlib.util.spec_from_file_location(
            "tracker_node_under_test", ROOT / "vidchain" / "nodes" / "tracker.py"
        )
        module = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(module)
        return module.TrackerNode
    finally:
        for name, old_module in previous.items():
            if old_module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old_module


TrackerNode = load_tracker_node()


class EventContractTests(unittest.TestCase):
    def test_tracker_consumes_canonical_time_and_detections(self):
        node = object.__new__(TrackerNode)
        node.tracker = Mock(
            process_frame=Mock(
                return_value={
                    "camera_motion": "static",
                    "tracked_subjects": ["person #1"],
                }
            )
        )
        frame = object()
        detections = [("person", 0, 1, 2, 3)]

        result = node.process({"current_frame": frame, "time": 12.5, "detections": detections})

        node.tracker.process_frame.assert_called_once_with(frame, detections, 12.5)
        self.assertEqual(["person #1"], result["tracks"])
        self.assertIs(result["tracks"], result["tracked_subjects"])

    def test_tracker_accepts_legacy_contract(self):
        node = object.__new__(TrackerNode)
        node.tracker = Mock(
            process_frame=Mock(return_value={"camera_motion": "static", "tracked_subjects": []})
        )
        frame = object()
        detections = [("car", 0, 1, 2, 3)]

        node.process({"current_frame": frame, "timestamp": 3.0, "raw_detections": detections})

        node.tracker.process_frame.assert_called_once_with(frame, detections, 3.0)


if __name__ == "__main__":
    unittest.main()
