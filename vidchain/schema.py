"""Shared event schema for VidChain sensor nodes."""

from typing import Any, Dict, List, Optional, Tuple, TypedDict


Detection = Tuple[str, int, int, int, int]


class EventContext(TypedDict, total=False):
    """Canonical timeline record with compatibility fields for older nodes."""

    video_path: str
    audio_path: Optional[str]
    current_frame: Any
    frame_idx: int
    time: float
    timestamp: float
    current_time: float
    skip_frame: bool
    objects: str
    detections: List[Detection]
    raw_detections: List[Detection]
    tracks: List[str]
    tracked_subjects: List[str]
    scene_description: str
    audio: Optional[str]
    ocr: Optional[str]
    action: str
    emotion: str
    camera_motion: str


class EvidenceItem(TypedDict, total=False):
    """One retrieved sensor observation supporting a query response."""

    text: str
    timestamp: float
    video_id: str
    modalities: List[str]
    relevance: float
    snapshot: str


class QueryResult(TypedDict, total=False):
    """Stable rich-response contract used by the SDK and REST API."""

    answer: str
    evidence: List[EvidenceItem]
    grounded: bool
    confidence: int
    telemetry: Dict[str, Any]
    snapshots: List[Dict[str, Any]]
    intent: str
