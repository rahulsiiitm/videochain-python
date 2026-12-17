from __future__ import annotations

import importlib.util
import pathlib
import sys
import types
import unittest
from unittest.mock import Mock


ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_rag_engine():
    stubs = {
        "vidchain.telemetry": {"HardwareMonitor": object},
        "dotenv": {"load_dotenv": lambda: None},
        "litellm": {"completion": Mock()},
    }
    previous = {name: sys.modules.get(name) for name in stubs}
    try:
        for name, attributes in stubs.items():
            module = types.ModuleType(name)
            for attribute, value in attributes.items():
                setattr(module, attribute, value)
            sys.modules[name] = module
        spec = importlib.util.spec_from_file_location(
            "rag_under_test", ROOT / "vidchain" / "rag.py"
        )
        module = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(module)
        return module.RAGEngine
    finally:
        for name, previous_module in previous.items():
            if previous_module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous_module


RAGEngine = load_rag_engine()


class RagEvidenceTests(unittest.TestCase):
    def make_engine(self, count=1):
        engine = object.__new__(RAGEngine)
        engine.top_k = 40
        engine.rerank_top_k = 25
        engine.reranker = None
        engine.vector_store = Mock()
        engine.vector_store.collection.count.return_value = count
        return engine

    def test_empty_collection_returns_stable_tuple(self):
        engine = self.make_engine(count=0)
        self.assertEqual(("", [], []), engine._retrieve("anything", "video-1"))

    def test_retrieval_returns_structured_evidence(self):
        engine = self.make_engine()
        engine.vector_store.collection.query.return_value = {
            "documents": [["[12.5s] | Visible: person"]],
            "metadatas": [[{"time": 12.5, "video_id": "video-1", "objects": "person"}]],
            "distances": [[0.25]],
        }

        context, documents, evidence = engine._retrieve("person", "video-1")

        self.assertEqual(documents[0], context)
        self.assertEqual(12.5, evidence[0]["timestamp"])
        self.assertEqual(["visual"], evidence[0]["modalities"])
        self.assertGreater(evidence[0]["relevance"], 0.0)

    def test_forensic_query_does_not_call_llm_without_evidence(self):
        engine = self.make_engine(count=0)
        engine._route_intent = Mock(return_value="VIDEO_SEARCH")
        engine.chat_history = []

        result = engine.query("Who entered?", video_id="video-1", return_raw=True)

        self.assertFalse(result["grounded"])
        self.assertEqual([], result["evidence"])
        self.assertEqual(0, result["confidence"])


if __name__ == "__main__":
    unittest.main()
