from typing import Any, Dict
from vidchain.nodes.base import BaseNode
from vidchain.processors.tracker import TemporalTracker

class TrackerNode(BaseNode):
    """
    A processing node that handles persistence and camera motion detection.
    Wraps the TemporalTracker processor which uses Lucas-Kanade optical flow.
    """
    
    def __init__(self):
        self.tracker = TemporalTracker()
    
    def process(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Processes the current frame for object tracking and camera motion.
        
        Args:
            context: Shared memory containing:
                - 'current_frame': np.ndarray (current video frame)
                - 'detections': latest YOLO outputs
                - 'time': float (current video time)
        """
        frame = context.get("current_frame")
        detections = context.get("detections", context.get("raw_detections", []))
        timestamp = context.get("time", context.get("timestamp", 0.0))
        
        if frame is None:
            return context
            
        # Execute Temporal Tracking logic (IK + IOU)
        tracker_results = self.tracker.process_frame(frame, detections, timestamp)
        
        # Inject results into context for subsequent nodes and indexing
        context["camera_motion"] = tracker_results.get("camera_motion", "static")
        context["tracks"] = tracker_results.get("tracked_subjects", [])
        context["tracked_subjects"] = context["tracks"]  # Compatibility alias
        
        return context
