"""
vidchain/client.py
------------------
Titan-Class Orchestration Layer.
Features: Zero-Config Ingestion, Lazy Model Loading, and Lifecycle Callbacks.
"""

import os
import uuid
import json
import importlib.util
from typing import Optional, Dict, Any, Callable, List
from vidchain.rag import RAGEngine
from vidchain.vectorstores.chroma import ChromaStore
from vidchain.vectorstores.graph import TemporalKnowledgeGraph


class VidChain:
    def __init__(self, config: Optional[Dict[str, Any]] = None, **kwargs):
        self.config = {
            "llm_provider":       "ollama/llama3",
            "embedding_provider": "BAAI/bge-base-en-v1.5",
            "db_path":            None,   # None = ephemeral; path = persistent
            "collection_name":    "video_index",
            "verbose":            True,
            "save_kb_json":       True,   # write knowledge_base.json alongside ChromaDB
            "kb_json_path":       "knowledge_base.json",
            "allow_unsafe_legacy_graph": False,
        }
        if config:
            self.config.update(config)
        
        # Merge keyword arguments into config
        if kwargs:
            self.config.update(kwargs)

        # Persistence: if db_path is provided, persist to disk
        db_path = self.config.get("db_path")

        self.vector_store = ChromaStore(
            persist_dir=db_path,
            collection_name=self.config["collection_name"],
            embedding_model=self.config["embedding_provider"],
        )


        # ── Knowledge Base Directory ──────────────────────────────────
        self.kb_dir = os.path.join(db_path, "knowledge_bases") if db_path else None
        if self.kb_dir:
            os.makedirs(self.kb_dir, exist_ok=True)

        self.rag_engine = RAGEngine(
            model_name=self.config["llm_provider"],
            vector_store=self.vector_store,
            embedding_model=self.config["embedding_provider"],
            kb_dir=self.kb_dir
        )

        # GraphRAG knowledge graph (Isolated per video)
        self.knowledge_graph = TemporalKnowledgeGraph()
        self.active_timeline: List[dict] = []
        self.active_video_id: Optional[str] = None
        
        # ── Master Intelligence (Global Knowledge Graph) ────────────────
        self.global_graph = TemporalKnowledgeGraph()
        
        # In multi-video mode, graphs are loaded on-demand by video_id
        self.graph_dir = os.path.join(db_path, "knowledge_graphs") if db_path else None
        if self.graph_dir:
            os.makedirs(self.graph_dir, exist_ok=True)
            # Load Master Graph for cross-video intelligence
            global_path = os.path.join(self.graph_dir, "global_graph.json")
            legacy_path = os.path.join(self.graph_dir, "global_graph.pkl")
            if os.path.exists(global_path):
                self.global_graph.load_from_disk(global_path)
            elif os.path.exists(legacy_path) and self.config["allow_unsafe_legacy_graph"]:
                if self.global_graph.load_from_disk(legacy_path, allow_unsafe_pickle=True):
                    self.global_graph.save_to_disk(global_path)
            if self.config["verbose"] and self.global_graph._is_built:
                print(f"[IRIS] Master Intelligence Loaded: {self.global_graph.describe()}")

    # ------------------------------------------------------------------
    # Core pipeline
    # ------------------------------------------------------------------

    def ingest(
        self,
        video_source: str,
        video_id: Optional[str] = None,
        progress_callback: Optional[Callable[[str, str], None]] = None,
        chain: Optional[Any] = None,
        **kwargs
    ) -> str:
        v_id = video_id or str(uuid.uuid4())[:8]
        _audio_path = None  # Internal tracking for nodes

        if self.config["verbose"]:
            print(f"\n[VidChain] Pipeline Start -> ID: {v_id}")
            print(f"[VidChain] Source: {video_source}")

        if chain:
            if self.config["verbose"]:
                print("[VidChain] Executing Custom VideoChain...")
            fused_timeline, _audio_path = chain.run(
                video_source, progress_callback=progress_callback
            )
        else:
            # ── High-Fidelity Default Pipeline ──────────────────────
            # This aligns the Web Dashboard with the 'analyze' CLI
            profile_modules = {
                "vision": ("ultralytics", "ollama"),
                "audio": ("whisper", "moviepy"),
                "ocr": ("easyocr",),
            }
            missing_profiles = [
                profile
                for profile, modules in profile_modules.items()
                if any(importlib.util.find_spec(module) is None for module in modules)
            ]
            if missing_profiles:
                extras = ",".join(missing_profiles)
                raise RuntimeError(
                    "The default ingestion pipeline needs optional sensor dependencies. "
                    f'Install them with: pip install "vidchain[{extras}]" '
                    'or use pip install "vidchain[full]".'
                )

            from vidchain.pipeline import VideoChain
            from vidchain.nodes import AdaptiveKeyframeNode, WhisperNode, LlavaNode, OcrNode, TrackerNode, YoloNode
            
            if self.config["verbose"]:
                print("[VidChain] Executing High-Fidelity Forensic Pipeline (VLM + Whisper + LK Tracking)...")
            
            # Build the same chain used in vidchain-analyze
            default_chain = VideoChain(
                nodes=[
                    AdaptiveKeyframeNode(change_threshold=5.0),
                    YoloNode(),
                    TrackerNode(),
                    WhisperNode(model_size="base"),
                    LlavaNode(model_name="moondream"), 
                    OcrNode(),
                ],
                frame_skip=15 # 2 FPS
            )
            results = default_chain.run(video_source, progress_callback=progress_callback)
            # Robust destructuring to prevent 'list has no get' error
            if isinstance(results, tuple):
                fused_timeline, _audio_path = results
            else:
                fused_timeline = results
                _audio_path = None

        self.active_timeline = fused_timeline
        self.active_video_id = v_id

        # ── Indexing Block ────────────────────────────────────────────
        if not fused_timeline:
            if self.config["verbose"]:
                print("[VidChain] Warning: No events detected. Skipping index.")
            return v_id

        if self.config["verbose"]:
            print(f"[VidChain] Indexing {len(fused_timeline)} events into ChromaDB...")
            
        self.vector_store.insert_video(
            video_id=v_id,
            chunk_texts=[self.rag_engine._serialize_entry(e) for e in fused_timeline],
            metadata=fused_timeline
        )
        self.rag_engine.is_ready = True
        
        # ── Build GraphRAG Knowledge Graphs ────────────────────────────
        # 1. Update Local Session Graph
        self.knowledge_graph = TemporalKnowledgeGraph()
        self.knowledge_graph.build_from_timeline(fused_timeline, video_id=v_id)
        # 2. Update Master Intelligence Graph (Additive)
        self.global_graph.build_from_timeline(fused_timeline, video_id=v_id)
        
        if self.config["verbose"]:
            print(f"[IRIS] Local Intel: {self.knowledge_graph.describe()}")
            print(f"[IRIS] Master Intel: {self.global_graph.describe()}")
            
        # ── Save Isolated Graphs ───────────────────────────────────────
        if self.graph_dir:
            # Save local
            per_video_graph = os.path.join(self.graph_dir, f"graph_{v_id}.json")
            self.knowledge_graph.save_to_disk(per_video_graph)
            # Save Master
            global_p = os.path.join(self.graph_dir, "global_graph.json")
            self.global_graph.save_to_disk(global_p)
            
            if self.config["verbose"]:
                print(f"[IRIS] Global Intelligence Sync'd -> {global_p}")

        # ── Write knowledge_base.json (Persistent Storage Only) ───────
        if self.config.get("save_kb_json", True):
            kb = {
                "metadata": {
                    "video_id":             v_id,
                    "source":               video_source,
                    "video_path":           video_source,
                    "audio_path":           _audio_path,
                    "total_events":         len(fused_timeline),
                },
                "timeline": fused_timeline
            }
            
            # Save to persistent storage if available
            db_path = self.config.get("db_path")
            if db_path:
                kb_dir = os.path.join(db_path, "knowledge_bases")
                os.makedirs(kb_dir, exist_ok=True)
                per_video_path = os.path.join(kb_dir, f"{v_id}.json")
                with open(per_video_path, "w", encoding="utf-8") as f:
                    json.dump(kb, f, indent=4, ensure_ascii=False)
                if self.config["verbose"]:
                    print(f"[VidChain] Forensic Knowledge Base archived -> {per_video_path}")

        self.active_timeline = fused_timeline
        if self.config["verbose"]:
            print(f"[VidChain] Ingestion Complete. {len(fused_timeline)} scenes indexed.")

        return v_id

    def _load_video_context(self, video_id: Optional[str]):
        """Hot-swaps the active knowledge graph based on the video context."""
        if not video_id:
            return
        if not self.graph_dir:
            if video_id != self.active_video_id:
                self.knowledge_graph = TemporalKnowledgeGraph()
            return

        graph = TemporalKnowledgeGraph()
        graph_path = os.path.join(self.graph_dir, f"graph_{video_id}.json")
        legacy_path = os.path.join(self.graph_dir, f"graph_{video_id}.pkl")
        loaded = graph.load_from_disk(graph_path) if os.path.exists(graph_path) else False
        if (
            not loaded
            and os.path.exists(legacy_path)
            and self.config["allow_unsafe_legacy_graph"]
        ):
            loaded = graph.load_from_disk(legacy_path, allow_unsafe_pickle=True)
            if loaded:
                graph.save_to_disk(graph_path)
        self.knowledge_graph = graph

    def ask(
        self, 
        query: str, 
        video_id: Optional[str] = None, 
        history: Optional[List[dict]] = None,
        stream: bool = False, 
        **kwargs
    ) -> Any:
        # 1. Load the specific graph for this video context
        self._load_video_context(video_id)

        # 2. Extract Local Context (High-Precision)
        local_context = ""
        if self.knowledge_graph._is_built:
            local_context = self.knowledge_graph.get_graph_context(query, video_id=video_id)
        
        # 3. Extract Global Context (Cross-Video Intel)
        global_context = ""
        if self.global_graph._is_built:
            global_context = self.global_graph.get_graph_context(query)
            
        # Keep local and global contexts separate. The RAG router selects the
        # appropriate scope and cannot leak cross-video facts into local answers.
        if "graph_context" not in kwargs:
            kwargs["graph_context"] = local_context
        if "global_graph_context" not in kwargs:
            kwargs["global_graph_context"] = global_context
            
        return self.rag_engine.query(query, stream=stream, history=history, video_id=video_id, **kwargs)

    # ------------------------------------------------------------------
    # Developer utilities
    # ------------------------------------------------------------------

    def summarize_video(self, video_id: str, mode: str = "concise", **kwargs) -> str:
        """Summarize one indexed video using its complete, ID-bound timeline.

        The depth keyword is accepted as a backwards-compatible alias for mode.
        """
        mode = kwargs.pop("depth", mode)
        if mode not in {"concise", "detailed"}:
            raise ValueError("mode must be either 'concise' or 'detailed'")

        timeline = self.get_video_timeline(video_id)
        request = (
            "Provide a brief summary of this video."
            if mode == "concise"
            else "Provide a detailed forensic summary of this video."
        )
        return self.ask(
            request,
            video_id=video_id,
            timeline=timeline,
            **kwargs,
        )

    def get_video_timeline(self, video_id: str) -> List[Dict[str, Any]]:
        """Retrieves the full event list for a specific video ID. Strictly ID-bound."""
        if not video_id:
            return []

        db_path = self.config.get("db_path")
        if db_path:
            kb_dir = os.path.join(db_path, "knowledge_bases")
            kb_path = os.path.join(kb_dir, f"{video_id}.json")
            
            if os.path.exists(kb_path):
                try:
                    with open(kb_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        events = data.get("timeline", [])
                        if events:
                            if self.config["verbose"]:
                                print(f"[VidChain] Context Reload Success -> ID {video_id} ({len(events)} events)")
                            return events
                except Exception as e:
                    print(f"[VidChain] [ERROR] Failed to load archived timeline for {video_id}: {e}")
        
        if self.active_video_id == video_id:
            return self.active_timeline

        return []

    def set_llm(self, model_identifier: str):
        if self.config["verbose"]:
            print(f"[VidChain] Switching LLM -> {model_identifier}")
        self.config["llm_provider"] = model_identifier
        self.rag_engine.model_name  = model_identifier

    def list_indexed_videos(self) -> List[str]:
        return list(set(self.vector_store.list_videos()))

    def purge_storage(self, video_id: Optional[str] = None):
        if video_id:
            # 1. Purge Vectors
            self.vector_store.delete_video(video_id)
            
            # 2. Scrub Global Intelligence (Neural Amnesia)
            if self.global_graph:
                self.global_graph.remove_video_context(video_id)
                # Save the updated Master Graph
                if self.graph_dir:
                    global_p = os.path.join(self.graph_dir, "global_graph.json")
                    self.global_graph.save_to_disk(global_p)

            # 3. Scrub Physical Artifacts
            db_path = self.config.get("db_path")
            if db_path:
                kb_path = os.path.join(db_path, "knowledge_bases", f"{video_id}.json")
                if os.path.exists(kb_path):
                    try:
                        with open(kb_path, "r", encoding="utf-8") as f:
                            kb_data = json.load(f)
                            v_path = kb_data.get("metadata", {}).get("source")
                            if v_path:
                                audio_p = v_path.rsplit(".", 1)[0] + "_pipeline_temp.wav"
                                if os.path.exists(audio_p):
                                    os.remove(audio_p)
                                    if self.config["verbose"]:
                                        print(f"[VidChain] Purged temp audio: {audio_p}")
                    except (OSError, ValueError) as e:
                        if self.config["verbose"]:
                            print(f"[VidChain] Could not clean temp audio for {video_id}: {e}")
                    os.remove(kb_path)
            
            if self.graph_dir:
                for suffix in (".json", ".pkl"):
                    p = os.path.join(self.graph_dir, f"graph_{video_id}{suffix}")
                    if os.path.exists(p):
                        os.remove(p)

            if self.config["verbose"]:
                print(f"[VidChain] Forensic memory fully purged for: {video_id}")
        else:
            # 1. Clear Vectors
            self.vector_store.client.delete_collection(self.config["collection_name"])
            
            # 2. Scrub Master Graph
            if self.graph_dir:
                for filename in ("global_graph.json", "global_graph.pkl"):
                    global_p = os.path.join(self.graph_dir, filename)
                    if os.path.exists(global_p):
                        os.remove(global_p)
                # Reset in-memory
                from vidchain.vectorstores.graph import TemporalKnowledgeGraph
                self.global_graph = TemporalKnowledgeGraph()
                
            if self.config["verbose"]:
                print("[VidChain] All global storage and master intelligence purged.")
