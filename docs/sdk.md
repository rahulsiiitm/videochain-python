# Python SDK

## The `VidChain` client

```python
from vidchain import VidChain

vc = VidChain(db_path="./vault")
```

`db_path` makes storage persistent. Without it, everything lives in memory and is lost on exit. Other options can be passed as keyword arguments or as a `config` dict:

| Option | Default | Description |
| :--- | :--- | :--- |
| `db_path` | `None` | Directory for vectors, graphs and knowledge bases |
| `llm_provider` | `ollama/llama3` | Reasoning model, any LiteLLM identifier |
| `embedding_provider` | `BAAI/bge-base-en-v1.5` | Sentence-transformers model used for the vector index |
| `collection_name` | `video_index` | ChromaDB collection |
| `verbose` | `True` | Print progress |
| `save_kb_json` | `True` | Write each video's timeline to `knowledge_bases/<id>.json` |
| `allow_unsafe_legacy_graph` | `False` | Load old `.pkl` graphs. Pickle can run code, so enable this only for files you trust |

### Methods

| Method | Description |
| :--- | :--- |
| `ingest(video_source, video_id=None, chain=None, progress_callback=None)` | Run the sensor pipeline, index the result and return the video id. Uses the default pipeline unless a `chain` is given |
| `ask(query, video_id=None, history=None, **kwargs)` | Answer a question. Add `return_raw=True` for the full payload (see below) |
| `summarize_video(video_id, mode="concise")` | Summarize one video. `mode` is `concise` or `detailed` |
| `get_video_timeline(video_id)` | The stored event list for a video |
| `list_indexed_videos()` | Ids of all indexed videos |
| `set_llm(model_identifier)` | Switch the reasoning model |
| `purge_storage(video_id=None)` | Delete one video's data, or everything when no id is given |

### Answer payload

With `return_raw=True`, `ask` returns a dict:

| Key | Meaning |
| :--- | :--- |
| `answer` | The reply text |
| `grounded` | `True` when retrieved evidence supports the answer |
| `confidence` | Retrieval-quality indicator from 0 to 95. It reflects how good the evidence is, not the probability the answer is true |
| `evidence` | List of `{text, timestamp, video_id, modalities, relevance}` |
| `snapshots` | Base64 JPEG frames at the cited timestamps (needs the original video file) |
| `intent` | Route chosen: `VIDEO_SUMMARY`, `VIDEO_SEARCH`, `GLOBAL_SEARCH` or `CONVERSATION` |
| `telemetry` | CPU, GPU and VRAM load during the call |

## Sensors (nodes)

Each sensor reads and extends a shared event for one sampled frame. Import them from `vidchain.nodes`. They load lazily, so unused ones never pull in their ML dependencies.

| Node | Extra | Adds |
| :--- | :--- | :--- |
| `AdaptiveKeyframeNode` | core | Skips frames that barely changed |
| `YoloNode` | `vision` | Object detections |
| `TrackerNode` | `vision` | Persistent object IDs and camera motion |
| `WhisperNode` | `audio` | Speech at the current time |
| `LlavaNode` | `vision` | Scene description from an Ollama vision model |
| `OcrNode` | `ocr` | On-screen text |
| `EmotionNode` | `emotion` | Facial emotion |
| `ActionNode` | `vision` | Activity classification |

## Custom pipelines

```python
from vidchain import VidChain
from vidchain.pipeline import VideoChain
from vidchain.nodes import AdaptiveKeyframeNode, LlavaNode, OcrNode, TrackerNode, YoloNode

vc = VidChain(db_path="./vault")

chain = VideoChain(
    nodes=[
        AdaptiveKeyframeNode(change_threshold=1.5),   # lower = more sensitive
        YoloNode(),
        TrackerNode(),
        LlavaNode(model_name="moondream"),
        OcrNode(),
    ],
    frame_skip=15,                                   # sample every 15th frame
)

video_id = vc.ingest("gate_camera_04.mp4", chain=chain)
print(vc.ask("Were there vehicles with visible plates after 14:00?", video_id=video_id))
```

Order matters: later nodes can use what earlier ones added. Put the keyframe node first so expensive nodes skip redundant frames.

### Writing your own node

Subclass `BaseNode` and implement `process`, which receives and returns the event dict:

```python
from vidchain.nodes import BaseNode

class BrightnessNode(BaseNode):
    def process(self, context):
        frame = context["current_frame"]
        context["brightness"] = float(frame.mean())
        return context
```

Set `context["skip_frame"] = True` to drop the current frame from the timeline.
