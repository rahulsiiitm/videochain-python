import os
import shutil
import tempfile
from typing import List, Dict, Any, Optional, Callable
import cv2  # type: ignore

from .nodes.base import BaseNode
from .schema import EventContext

class VideoChain:
    """
    The orchestrator for executing composable edge-vision pipelines.
    Runs a list of nodes sequentially per frame.
    """
    def __init__(self, nodes: List[BaseNode], frame_skip: int = 30):
        """
        Args:
            nodes (List[BaseNode]): The sequence of nodes to execute.
            frame_skip (int): The number of frames to skip to accelerate processing.
        """
        self.nodes = nodes
        self.frame_skip = frame_skip
        
    def run(
        self, 
        video_path: str, 
        audio_path: Optional[str] = None,
        progress_callback: Optional[Callable[[str, str], None]] = None
    ) -> tuple[List[Dict[str, Any]], Optional[str]]:
        """
        Executes the chain over the given video with real-time telemetry.
        Returns:
            (timeline, effective_audio_path)
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")
            
        # ── Audio extraction (Automatic) ──────────────────────────
        _audio_path = audio_path
        temp_dir: Optional[str] = None
        if _audio_path is None:
            from moviepy import VideoFileClip
            # Extract into a private temp dir (never next to the source video);
            # it is removed when the run finishes, even on failure.
            temp_dir = tempfile.mkdtemp(prefix="vidchain_audio_")
            temp_audio = os.path.join(temp_dir, "audio.wav")
            try:
                with VideoFileClip(video_path) as clip:
                    if clip.audio:
                        print(f"[VideoChain] Extracting audio for Whisper node...")
                        clip.audio.write_audiofile(temp_audio, fps=16000, logger=None)
                        _audio_path = temp_audio
            except Exception as e:
                print(f"[VideoChain] Warning: Audio extraction failed - {e}")
        
        print(f"[VideoChain] Initializing pipeline with {len(self.nodes)} nodes...")
        
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        
        timeline = []
        frame_idx = 0
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Check if we should process this specific frame based on frame_skip
                if frame_idx % self.frame_skip == 0:
                    current_time = round(frame_idx / fps, 2)
                    
                    # Initialize shared memory context
                    context: EventContext = {
                        "video_path": video_path,
                        "audio_path": _audio_path,
                        "current_frame": frame,
                        "current_time": current_time,
                        "time": current_time,  # Normalized key for RAG compatibility
                        "timestamp": current_time,  # Backwards-compatible alias
                        "frame_idx": frame_idx
                    }
                    
                    # Sequentially execute each node
                    skip_entire_frame = False
                    for node in self.nodes:
                        if progress_callback:
                            progress_callback(node.__class__.__name__, f"Analyzing at {current_time}s...")
                        context = node.process(context)
                        if context.get("skip_frame", False):
                            skip_entire_frame = True
                            break
                    
                    if not skip_entire_frame:
                        # Clean up memory-heavy items before saving to timeline
                        if "current_frame" in context:
                            del context["current_frame"]
                        timeline.append(context)
                
                # ALWAYS increment index to maintain real-world temporal sync
                frame_idx += 1
                
        finally:
            cap.release()
            if temp_dir:
                shutil.rmtree(temp_dir, ignore_errors=True)

        print(f"[VideoChain] Pipeline complete. Extracted {len(timeline)} events.")
        # Pipeline-owned temp audio is deleted above, so only caller-provided audio is reported.
        return timeline, audio_path
