from __future__ import annotations

import importlib.util
import pathlib
import sys
import types
import unittest
from unittest.mock import Mock


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_client_class():
    stubs = {
        "vidchain.rag": ("RAGEngine",),
        "vidchain.vectorstores.chroma": ("ChromaStore",),
        "vidchain.vectorstores.graph": ("TemporalKnowledgeGraph",),
    }
    previous = {name: sys.modules.get(name) for name in stubs}
    try:
        for name, attributes in stubs.items():
            module = types.ModuleType(name)
            for attribute in attributes:
                setattr(module, attribute, type(attribute, (), {}))
            sys.modules[name] = module

        spec = importlib.util.spec_from_file_location(
            "vidchain_client_under_test", ROOT / "vidchain" / "client.py"
        )
        module = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(module)
        return module.VidChain
    finally:
        for name, old_module in previous.items():
            if old_module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old_module


VidChain = load_client_class()


class SummaryCompatibilityTests(unittest.TestCase):
    def make_client(self):
        client = object.__new__(VidChain)
        client.active_video_id = "video-1"
        client.active_timeline = [{"time": 0.0, "objects": "person"}]
        client.get_video_timeline = Mock(return_value=client.active_timeline)
        client.ask = Mock(return_value="summary")
        return client

    def test_concise_summary_uses_complete_timeline(self):
        client = self.make_client()
        result = client.summarize_video("video-1", mode="concise")

        self.assertEqual("summary", result)
        client.ask.assert_called_once_with(
            "Provide a brief summary of this video.",
            video_id="video-1",
            timeline=client.active_timeline,
        )

    def test_depth_alias_remains_supported(self):
        client = self.make_client()
        client.summarize_video("video-1", depth="detailed")
        self.assertIn("detailed forensic summary", client.ask.call_args.args[0])

    def test_invalid_summary_mode_is_rejected(self):
        client = self.make_client()
        with self.assertRaises(ValueError):
            client.summarize_video("video-1", mode="unknown")


if __name__ == "__main__":
    unittest.main()
