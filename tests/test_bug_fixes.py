"""Regression tests for the 1.1 bug-fix pass."""

from __future__ import annotations

import importlib.util
import os
import pathlib
import sys
import tempfile
import types
import unittest
from unittest.mock import MagicMock, Mock

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _load(name: str, relative: str, stubs: dict[str, dict] | None = None):
    """Load a module from source with optional stub modules, without side effects."""
    stubs = stubs or {}
    previous = {key: sys.modules.get(key) for key in stubs}
    try:
        for key, attributes in stubs.items():
            module = types.ModuleType(key)
            for attribute, value in attributes.items():
                setattr(module, attribute, value)
            sys.modules[key] = module
        spec = importlib.util.spec_from_file_location(name, ROOT / relative)
        module = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(module)
        return module
    finally:
        for key, old in previous.items():
            if old is None:
                sys.modules.pop(key, None)
            else:
                sys.modules[key] = old


class SummarizerTests(unittest.TestCase):
    def test_vlm_caption_is_included(self):
        module = _load(
            "summarizer_under_test",
            "vidchain/core/summarizer.py",
            {"litellm": {"completion": Mock()}},
        )
        text = module.VideoSummarizer()._serialize_for_summary(
            {"time": 4.0, "scene_description": "A man opens a door", "action": "walking"}
        )
        self.assertIn("A man opens a door", text)
        self.assertIn("[4.0s]", text)


class ChromaStoreTests(unittest.TestCase):
    def _store(self):
        chroma = _load(
            "chroma_under_test",
            "vidchain/vectorstores/chroma.py",
            {
                "chromadb": {},
                "chromadb.config": {"Settings": object},
                "chromadb.utils": {"embedding_functions": types.SimpleNamespace()},
            },
        )
        store = chroma.ChromaStore.__new__(chroma.ChromaStore)
        store.collection = MagicMock()
        return chroma, store

    def test_reingest_replaces_instead_of_adding_duplicates(self):
        _, store = self._store()
        store.add_events("vid1", ["[1s] a", "[2s] b"], [{"time": 1}, {"time": 2}])
        store.collection.delete.assert_called_once_with(where={"video_id": "vid1"})
        store.collection.upsert.assert_called_once()
        store.collection.add.assert_not_called()

    def test_embedding_model_is_configurable(self):
        embedding_functions = types.SimpleNamespace(
            SentenceTransformerEmbeddingFunction=MagicMock(return_value="embedder")
        )
        chroma = _load(
            "chroma_cfg_under_test",
            "vidchain/vectorstores/chroma.py",
            {
                "chromadb": {"EphemeralClient": lambda: MagicMock()},
                "chromadb.config": {"Settings": object},
                "chromadb.utils": {"embedding_functions": embedding_functions},
            },
        )
        chroma.ChromaStore(embedding_model="custom/model")
        embedding_functions.SentenceTransformerEmbeddingFunction.assert_called_once_with(
            model_name="custom/model"
        )


class RagStreamTests(unittest.TestCase):
    def test_stream_request_is_rejected_explicitly(self):
        rag = _load(
            "rag_stream_under_test",
            "vidchain/rag.py",
            {
                "vidchain.telemetry": {"HardwareMonitor": object},
                "dotenv": {"load_dotenv": lambda: None},
                "litellm": {"completion": Mock()},
            },
        )
        engine = rag.RAGEngine.__new__(rag.RAGEngine)
        with self.assertRaises(NotImplementedError):
            engine.query("hello", stream=True)


class PipelineAudioTests(unittest.TestCase):
    def test_temp_audio_is_not_left_next_to_video(self):
        try:
            import cv2
            import numpy as np
        except ImportError as exc:
            self.skipTest(str(exc))

        created: list[str] = []

        class FakeClip:
            audio = True

            def __init__(self, _path):
                pass

            def __enter__(self):
                outer = self

                class Audio:
                    def write_audiofile(self, target, **_kwargs):
                        created.append(target)
                        pathlib.Path(target).write_bytes(b"wav")

                outer.audio = Audio()
                return outer

            def __exit__(self, *_args):
                return False

        previous = sys.modules.get("moviepy")
        sys.modules["moviepy"] = types.SimpleNamespace(VideoFileClip=FakeClip)
        try:
            from vidchain.pipeline import VideoChain

            with tempfile.TemporaryDirectory() as folder:
                video = os.path.join(folder, "clip.avi")
                writer = cv2.VideoWriter(
                    video, cv2.VideoWriter_fourcc(*"MJPG"), 5.0, (32, 32)
                )
                for _ in range(3):
                    writer.write(np.zeros((32, 32, 3), dtype=np.uint8))
                writer.release()

                timeline, audio = VideoChain(nodes=[], frame_skip=1).run(video)

                self.assertEqual(len(timeline), 3)
                self.assertIsNone(audio)
                self.assertEqual(os.listdir(folder), ["clip.avi"])
                self.assertEqual(len(created), 1)
                self.assertFalse(os.path.exists(created[0]))
        finally:
            if previous is None:
                sys.modules.pop("moviepy", None)
            else:
                sys.modules["moviepy"] = previous


class ServerQueryErrorTests(unittest.TestCase):
    def test_query_failure_returns_error_status_and_rejects_stream(self):
        try:
            from fastapi.testclient import TestClient
            from vidchain import serve
        except ImportError as exc:  # server extra not installed
            self.skipTest(str(exc))

        class BrokenEngine:
            def get_video_timeline(self, _video_id):
                return []

            def ask(self, *_args, **_kwargs):
                raise RuntimeError("model exploded")

        with tempfile.TemporaryDirectory() as folder:
            old = (serve.vc, serve.SESSIONS_DIR)
            serve.vc = BrokenEngine()
            serve.SESSIONS_DIR = os.path.join(folder, "sessions")
            try:
                client = TestClient(serve.app)
                failed = client.post("/api/query", json={"query": "hi"})
                self.assertEqual(failed.status_code, 500)
                self.assertEqual(failed.json()["status"], "error")

                streamed = client.post("/api/query", json={"query": "hi", "stream": True})
                self.assertEqual(streamed.status_code, 400)
            finally:
                serve.vc, serve.SESSIONS_DIR = old


if __name__ == "__main__":
    unittest.main()
