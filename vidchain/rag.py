import os
import json
import base64
import traceback
from typing import Any, List, Dict, Optional
from vidchain.telemetry import HardwareMonitor
from vidchain.schema import EvidenceItem, QueryResult
from dotenv import load_dotenv
from litellm import completion

load_dotenv()

# ---------------------------------------------------------------------------
# RAG Engine
# ---------------------------------------------------------------------------

class RAGEngine:
    def __init__(
        self,
        model_name: str = "ollama/llama3",
        vector_store: Any = None,
        embedding_model: str = "BAAI/bge-base-en-v1.5",
        reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        top_k: int = 40,          
        rerank_top_k: int = 25,    
        temporal_window: int = 2, 
        kb_dir: Optional[str] = None,
    ):
        self.model_name = model_name
        self.vector_store = vector_store
        self.embedding_model = embedding_model
        self.top_k = top_k
        self.rerank_top_k = rerank_top_k
        self.temporal_window = temporal_window
        self.kb_dir = kb_dir
        
        # Load Reranker once to save VRAM later
        print(f"[INFO] Booting IRIS Reranker...")
        try:
            from sentence_transformers import CrossEncoder

            self.reranker = CrossEncoder(reranker_model)
        except Exception as e:
            print(f"[ERROR] Reranker failed to load: {e}. Standard search will be used.")
            self.reranker = None
        
        self.chat_history: list = [] 
        self.is_ready = True if vector_store else False

        print(f"[INFO] IRIS Intelligence online.")

    @staticmethod
    def _serialize_entry(e: dict) -> str:
        """Standardizes how video events look to the LLM."""
        ts = e.get('time') or e.get('current_time') or e.get('timestamp', 0)
        parts = [f"[{ts}s]"]
        if e.get("scene"): parts.append(f"Environment: {e['scene']}")
        if e.get("scene_description"): parts.append(f"Scene: {e['scene_description']}")
        if e.get("action"): parts.append(f"Activity: {e['action']}")
        if e.get("objects"): parts.append(f"Visible: {e['objects']}")
        if e.get("ocr"): parts.append(f"Text on screen: {e['ocr']}")
        if e.get("audio"): parts.append(f"Voice/Speech: \"{e['audio']}\"")
        if e.get("emotion"): parts.append(f"Mood: {e['emotion']}")
        if e.get("camera_motion") and e.get("camera_motion") != "static":
            parts.append(f"Camera movement: {e['camera_motion']}")
        return " | ".join(parts)

    def _get_snapshot(self, video_path: str, timestamp: float) -> Optional[str]:
        """Extracts a frame from the video at a specific timestamp and returns it as a base64 string."""
        if not video_path or not os.path.exists(video_path):
            return None
        try:
            import cv2

            cap = cv2.VideoCapture(video_path)
            # Set position in milliseconds
            cap.set(cv2.CAP_PROP_POS_MSEC, timestamp * 1000)
            ret, frame = cap.read()
            cap.release()
            
            if ret:
                # Resize for chat performance (max 480p width)
                h, w = frame.shape[:2]
                if w > 480:
                    new_h = int(h * (480 / w))
                    frame = cv2.resize(frame, (480, new_h))
                
                _, buffer = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                return base64.b64encode(buffer).decode('utf-8')
        except Exception as e:
            print(f"[IRIS] Snapshot extraction failed: {e}")
        return None

    @staticmethod
    def _build_system_prompt(context: str) -> str:
        """Constructs a Friendly but Direct Video Assistant persona."""
        return f"""
        You are I.R.I.S. (Intelligent Retrieval & Insight System), a friendly and professional Video Assistant. 
        Your goal is to help users understand their video content with clear, helpful, and ON-POINT responses.

        CORE DIRECTIVES:
        1. BE DIRECT & FRIENDLY: Keep your helpful IRIS persona. A very brief friendly greeting is okay, but get to the answer immediately. No long introductory paragraphs.
        2. ON-POINT CONTENT: Do not provide a full video summary unless explicitly asked. Focus entirely on answering the user's specific question.
        3. CHRONOLOGICAL EVIDENCE: Support your answers with specific timestamps from the sensor logs.
        4. SENSOR EVIDENCE:
           - Speech, OCR, object detection, and VLM captions can all contain errors.
           - Treat observations as evidence, not certainty, and state uncertainty when signals conflict.
           - Visuals/Llava: Use for general appearance and context.
           - Camera Motion: Use to differentiate between subject movement and camera panning.
        5. TEMPORAL PERSISTENCE: If you see a time gap between two logs (e.g., [10s] and [15s]), assume the state, visuals, and actions of the first log persisted throughout that entire duration until the next log begins.
        6. TEMPORAL CONTEXT: Use the Provided GraphRAG facts to cross-reference multi-video events and camera behavior.

        SENSOR LOG DATA:
        {context}
        """

    def _inject_graph_context(self, prompt: str, graph_context: str) -> str:
        """Append GraphRAG temporal facts to the prompt if available."""
        if not graph_context:
            return prompt
        return prompt + f"\n\n## TEMPORAL KNOWLEDGE GRAPH (Entity Tracking Facts):\n{graph_context}"

    @staticmethod
    def _timestamp(document: str, metadata: Dict[str, Any]) -> float:
        for key in ("time", "current_time", "timestamp"):
            try:
                return float(metadata[key])
            except (KeyError, TypeError, ValueError):
                continue
        try:
            return float(document.split("s]", 1)[0].strip("["))
        except (ValueError, IndexError):
            return 0.0

    @staticmethod
    def _modalities(metadata: Dict[str, Any]) -> List[str]:
        mapping = {
            "scene": "visual",
            "scene_description": "visual",
            "objects": "visual",
            "tracks": "tracking",
            "tracked_subjects": "tracking",
            "ocr": "ocr",
            "audio": "audio",
            "action": "action",
            "emotion": "emotion",
            "camera_motion": "motion",
        }
        return sorted(
            {
                modality
                for key, modality in mapping.items()
                if metadata.get(key) not in (None, "", "n/a", "none", [])
            }
        )

    @classmethod
    def _evidence_from_timeline(
        cls, timeline: List[Dict[str, Any]], video_id: Optional[str], limit: int = 8
    ) -> List[EvidenceItem]:
        evidence: List[EvidenceItem] = []
        for event in timeline[:limit]:
            text = cls._serialize_entry(event)
            evidence.append(
                {
                    "text": text,
                    "timestamp": cls._timestamp(text, event),
                    "video_id": video_id or "",
                    "modalities": cls._modalities(event),
                    "relevance": 1.0,
                }
            )
        return evidence

    @staticmethod
    def _evidence_confidence(evidence: List[EvidenceItem]) -> int:
        """Return a deterministic retrieval-quality indicator, not a truth probability."""
        if not evidence:
            return 0
        relevance = [float(item.get("relevance", 0.0)) for item in evidence]
        mean_relevance = sum(relevance) / len(relevance)
        return min(95, round(40 + (40 * mean_relevance) + min(15, len(evidence) * 3)))

    def _retrieve(
        self, question: str, video_id: Optional[str] = None
    ) -> tuple[str, List[str], List[EvidenceItem]]:
        """Retrieves, reranks, and chronologically sorts video events from ChromaDB."""
        if not self.vector_store:
            return "", [], []

        try:
            collection_count = self.vector_store.collection.count()
            if collection_count == 0:
                return "", [], []
            where_filter = {"video_id": video_id} if video_id else None
            results = self.vector_store.collection.query(
                query_texts=[question],
                n_results=min(self.top_k, collection_count),
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )

            if not results or not results['documents'][0]:
                return "", [], []

            documents = results["documents"][0]
            metadatas = (results.get("metadatas") or [[]])[0]
            distances = (results.get("distances") or [[]])[0]
            candidates = [
                {
                    "document": document,
                    "metadata": metadatas[index] if index < len(metadatas) else {},
                    "distance": distances[index] if index < len(distances) else None,
                }
                for index, document in enumerate(documents)
            ]
            
            # Reranking with Graceful Degradation
            if self.reranker:
                try:
                    pairs = [[question, item["document"]] for item in candidates]
                    scores = self.reranker.predict(pairs)
                    for item, score in zip(candidates, scores):
                        item["rerank_score"] = float(score)
                    ranked = sorted(
                        candidates, key=lambda item: item["rerank_score"], reverse=True
                    )
                    top_items = ranked[:self.rerank_top_k]
                except Exception as re:
                    print(f"[WARNING] Reranker failed: {re}. Using first-order retrieval.")
                    top_items = candidates[:self.rerank_top_k]
            else:
                top_items = candidates[:self.rerank_top_k]

            # Chronological Sort
            top_items.sort(
                key=lambda item: self._timestamp(item["document"], item["metadata"])
            )
            top_docs = [item["document"] for item in top_items]
            evidence: List[EvidenceItem] = []
            for item in top_items:
                distance = item.get("distance")
                relevance = 0.5 if distance is None else 1.0 / (1.0 + max(0.0, float(distance)))
                metadata = item["metadata"]
                evidence.append(
                    {
                        "text": item["document"],
                        "timestamp": self._timestamp(item["document"], metadata),
                        "video_id": str(metadata.get("video_id") or video_id or ""),
                        "modalities": self._modalities(metadata),
                        "relevance": round(relevance, 4),
                    }
                )

            return "\n".join(top_docs), top_docs, evidence
        except Exception as e:
            print(f"[ERROR] Retrieval logic failure: {e}")
            return "", [], []

    # ------------------------------------------------------------------
    # Intent Routing (Phase Recognition)
    # ------------------------------------------------------------------
    
    def _route_intent(self, user_input: str) -> str:
        """Agentic Router: Decides if we search locally, globally, summarize, or just chat."""
        prompt = f"""You are the intent classifier for the IRIS Intelligence Suite.
        Classify this message into EXACTLY ONE category:

        1. VIDEO_SUMMARY: Specifically asking for a summary, overview, story, or "what happened" in THIS video.
        2. VIDEO_SEARCH: Specifically asking about who, when, what, or where in THIS specific video (forensic query).
        3. GLOBAL_SEARCH: Asking about entities, patterns, or history across ALL videos or "have you seen this before".
        4. CONVERSATION: General greetings, meta-talk, or unrelated questions.

        User Message: "{user_input}"
        Output only the category name."""
        
        try:
            api_base = "http://localhost:11434" if "ollama" in self.model_name.lower() else None
            response = completion(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=20,
                temperature=0.0,
                api_base=api_base
            )
            res_content = response.choices[0].message.content.strip().upper() #type: ignore
            
            if "GLOBAL" in res_content: return "GLOBAL_SEARCH"
            if "SUMMARY" in res_content: return "VIDEO_SUMMARY"
            if "SEARCH" in res_content or "VIDEO" in res_content: return "VIDEO_SEARCH"
            return "CONVERSATION"
        except Exception as e:
            print(f"[WARNING] Agentic Router failed: {e}. Defaulting to VIDEO_SEARCH.")
            return "VIDEO_SEARCH"

    def query(
        self,
        user_question: str,
        stream: bool = False,
        history: Optional[List[dict]] = None,
        **kwargs,
    ) -> str | QueryResult:
        """
        Agentic Execution Loop with session-bound memory.
        If 'history' is provided, it uses that instead of self.chat_history.
        """
        if stream:
            raise NotImplementedError(
                "Streaming responses are not supported yet; call with stream=False."
            )

        # 1. Route Intent
        intent = self._route_intent(user_question)
        print(f"[Agentic AI] Active Phase: {intent}")

        # ── PHASE 3 & 2: CONTEXT GATHERING ──────────────────────────
        context_str = ""
        evidence: List[EvidenceItem] = []
        graph_context = (
            kwargs.get("global_graph_context", "")
            if intent == "GLOBAL_SEARCH"
            else kwargs.get("graph_context", "")
        )

        # ── PHASE 2: SUMMARIZE ──────────────────────────────────────
        if intent == "VIDEO_SUMMARY":
            from vidchain.core.summarizer import VideoSummarizer
            timeline = kwargs.get("timeline")
            
            if not timeline or len(timeline) == 0:
                print(f"[Agentic AI] [FALLBACK] Timeline missing for summary. Pivoting to Aggressive Forensic Search...")
                # Automatic Fallback: Use search retrieval to build a summary context
                context_str, _, evidence = self._retrieve(
                    "Top forensic events and overall summary of the video",
                    video_id=kwargs.get("video_id"),
                )
                if context_str:
                    # Reroute to a detailed conversational report using the search context
                    user_question = f"Provide a detailed forensic summary based on these observations: {user_question}"
                else:
                    err_msg = "I cannot summarize the video without its knowledge base. Please re-ingest the video source first."
                    if "return_raw" in kwargs:
                        return {
                            "answer": err_msg,
                            "telemetry": {},
                            "confidence": 0,
                            "evidence": [],
                            "grounded": False,
                            "intent": intent,
                        }
                    return err_msg
            else:
                video_id = kwargs.get("video_id")
                # ── Instant Recall Check ────────────────────────────────
                if self.kb_dir and video_id:
                    kb_path = os.path.join(self.kb_dir, f"{video_id}.json")
                    if os.path.exists(kb_path):
                        try:
                            with open(kb_path, "r", encoding="utf-8") as f:
                                kb_data = json.load(f)
                                if kb_data.get("summary"):
                                    print(f"[IRIS] Instant Recall: Summary retrieved from cache for {video_id}")
                                    cached_answer = kb_data["summary"]
                                    if "return_raw" in kwargs:
                                        cached_evidence = self._evidence_from_timeline(
                                            timeline, video_id
                                        )
                                        return {
                                            "answer": cached_answer,
                                            "telemetry": {},
                                            "confidence": self._evidence_confidence(cached_evidence),
                                            "evidence": cached_evidence,
                                            "grounded": bool(cached_evidence),
                                            "intent": intent,
                                        }
                                    return cached_answer
                        except (OSError, ValueError) as e:
                            print(f"[WARNING] Summary cache unreadable for {video_id}: {e}")

                print(f"[Agentic AI] Summarizing {len(timeline)} forensic events...")
                summarizer = VideoSummarizer(model_name=self.model_name)
                status_cb = kwargs.get("status_callback")
                # Detect desired output length from user's own words
                _q_lower = user_question.lower()
                if any(w in _q_lower for w in ["one sentence", "1 sentence", "brief", "short", "quick", "tldr", "tl;dr", "in a word"]):
                    _mode = "concise"
                else:
                    _mode = "detailed"
                answer = summarizer.generate(timeline, mode=_mode, original_request=user_question, status_callback=status_cb)
                
                # ── Cache for Future Retrieval ──────────────────────────
                if self.kb_dir and video_id:
                    kb_path = os.path.join(self.kb_dir, f"{video_id}.json")
                    if os.path.exists(kb_path):
                        try:
                            with open(kb_path, "r", encoding="utf-8") as f:
                                kb_data = json.load(f)
                            kb_data["summary"] = answer
                            with open(kb_path, "w", encoding="utf-8") as f:
                                json.dump(kb_data, f, indent=4, ensure_ascii=False)
                            print(f"[IRIS] Intelligence archived for {video_id}")
                        except (OSError, ValueError) as e:
                            print(f"[WARNING] Could not cache summary for {video_id}: {e}")

                if "return_raw" in kwargs:
                    summary_evidence = self._evidence_from_timeline(timeline, video_id)
                    return {
                        "answer": answer,
                        "telemetry": {},
                        "confidence": self._evidence_confidence(summary_evidence),
                        "evidence": summary_evidence,
                        "grounded": bool(summary_evidence),
                        "intent": intent,
                    }
                return answer

        # ── PHASE 3: FORENSIC QUERY ─────────────────────────────────
        top_nodes = []
        if intent == "GLOBAL_SEARCH":
            # Cross-video retrieval: Search everything in ChromaDB
            context_str, top_nodes, evidence = self._retrieve(user_question, video_id=None)
            print(f"[Agentic AI] Global Intelligence scanning all forensic assets...")
        elif intent == "VIDEO_SEARCH":
            # Localized retrieval: Search only the current video context
            context_str, top_nodes, evidence = self._retrieve(
                user_question, video_id=kwargs.get("video_id")
            )

        if intent in {"VIDEO_SEARCH", "GLOBAL_SEARCH"} and not context_str:
            answer = (
                "I could not find supporting evidence for that question in the indexed video data. "
                "Try a more specific query or re-ingest the source."
            )
            if "return_raw" in kwargs:
                return {
                    "answer": answer,
                    "telemetry": {},
                    "confidence": 0,
                    "evidence": [],
                    "grounded": False,
                    "intent": intent,
                    "snapshots": [],
                }
            return answer
            
        # ── PHASE 1: CONVERSATION (or combined reasoning) ────────────
        system_prompt = self._build_system_prompt(context_str)
        if intent == "GLOBAL_SEARCH":
            system_prompt += "\n\nNote: You are in GLOBAL MASTER INTELLIGENCE mode. Access your entire video database to find patterns across all videos."
        
        if graph_context:
            system_prompt = self._inject_graph_context(system_prompt, graph_context)
        
        # If it's just a chat, we skip the heavy context search but keep persona
        if intent == "CONVERSATION" and not context_str:
            system_prompt += "\n\nNote: This is a conversational exchange. Be brief and professional."

        # Use external history if provided, fallback to instance memory
        active_history = history if history is not None else self.chat_history

        messages = [{"role": "system", "content": system_prompt}]
        if active_history:
            messages.extend(active_history[-4:]) # Context window for memory
        messages.append({"role": "user", "content": user_question})

        # ── NEURAL HUD & TELEMETRY ─────────────────────────────────────
        telemetry_stats = {}
        with HardwareMonitor() as hud:
            try:
                print(f"[Agentic AI] Consulting LLM ({self.model_name})...")
                # Force local Ollama endpoint connection
                api_base = "http://localhost:11434" if "ollama" in self.model_name.lower() else None
                response = completion(model=self.model_name, messages=messages, api_base=api_base)
                
                # ── EVIDENCE SNAPSHOTS (Neural Lens) ────────────────────────
                snapshots = []
                if top_nodes and kwargs.get("video_id"):
                    video_path = kwargs.get("video_source") # Passed from serve.py
                    # Get snapshots for top 3 most relevant nodes
                    for node_text in top_nodes[:3]:
                        try:
                            ts = float(node_text.split('s]')[0].strip('['))
                            img_b64 = self._get_snapshot(video_path, ts)
                            if img_b64:
                                snapshots.append({"timestamp": ts, "data": img_b64})
                        except (ValueError, IndexError) as e:
                            print(f"[IRIS] Skipping snapshot for malformed node: {e}")
                            continue

                # Extract structured intel
                answer = response.choices[0].message.content.strip() #type: ignore
                confidence = self._evidence_confidence(evidence)
                
                # ── PERSISTENCE ───────────────────────────────────────────
                if history is None:
                    self.chat_history.append({"role": "user", "content": user_question})
                    self.chat_history.append({"role": "assistant", "content": answer})

                telemetry_stats = hud.get_stats()
                
                # Return the rich forensic payload
                if "return_raw" in kwargs: # Support for unified API relay
                    return {
                        "answer": answer,
                        "telemetry": telemetry_stats,
                        "confidence": confidence,
                        "snapshots": snapshots,
                        "evidence": evidence,
                        "grounded": bool(evidence),
                        "intent": intent,
                    }
                
                return answer

            except Exception as e:
                traceback.print_exc()
                answer = f"[ERROR] IRIS logic failure: {e}"
                confidence = 0
                
            telemetry_stats = hud.get_stats()

        # Return the rich forensic payload
        if "return_raw" in kwargs: # Support for unified API relay
            return {
                "answer": answer,
                "telemetry": telemetry_stats,
                "confidence": confidence,
                "evidence": evidence,
                "grounded": False,
                "intent": intent,
            }
        
        return answer
