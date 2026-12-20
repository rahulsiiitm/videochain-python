<div align="center">

# VidChain

**Ask your videos questions. Get answers with timestamps and proof.**

A local-first multimodal RAG framework that turns raw footage into a searchable, citable knowledge base. Runs on your machine by default, so your video never leaves it.

[![PyPI](https://img.shields.io/pypi/v/vidchain?style=flat-square&color=blue)](https://pypi.org/project/vidchain/)
[![Python](https://img.shields.io/pypi/pyversions/vidchain?style=flat-square)](https://pypi.org/project/vidchain/)
[![Downloads](https://static.pepy.tech/badge/vidchain)](https://pepy.tech/project/vidchain)
[![CI](https://img.shields.io/github/actions/workflow/status/rahulsiiitm/videochain-python/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/rahulsiiitm/videochain-python/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow?style=flat-square)](https://github.com/rahulsiiitm/videochain-python/blob/main/LICENSE)

</div>

---

## Why VidChain

Most video-QA tools caption a few frames and hope for the best. VidChain reads the whole video through several independent sensors, fuses them into one timeline, and makes every answer point back to the moments it came from.

- **Answers you can verify.** Each response carries the timestamped evidence it used, a `grounded` flag, and a snapshot of the cited frame. If there is no supporting evidence, it says so instead of guessing.
- **Many senses, one timeline.** Objects, tracking, speech, on-screen text, scene captions, camera motion and optional emotion or action cues are merged per moment.
- **Knows who and when, across videos.** A temporal knowledge graph tracks entities within a video, and a global graph links them across everything you have ingested.
- **Local by default.** Vision and reasoning run on-device through Ollama. Cloud models are an explicit opt-in via LiteLLM.
- **Handles long footage.** Adaptive keyframing skips redundant frames, and a map-reduce summarizer condenses hours of video without hitting context limits.

![The IRIS dashboard answering a question about an ingested video](https://raw.githubusercontent.com/rahulsiiitm/videochain-python/main/assets/iris_v09_chat.png)

## Quick start

**1. Install** (a GPU build of PyTorch is recommended; CPU works but is slow):

```bash
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
pip install "vidchain[full]"
```

**2. Pull the default local models** with [Ollama](https://ollama.com):

```bash
ollama pull moondream   # vision-language model
ollama pull llama3      # reasoning model
```

**3. Check your setup:**

```bash
vidchain-doctor --profile full
```

**4. Use it from Python:**

```python
from vidchain import VidChain

vc = VidChain(db_path="./vault")                    # persistent storage
video_id = vc.ingest("interview.mp4")               # run the sensor pipeline and index it

print(vc.ask("What is the main topic?", video_id=video_id))
print(vc.summarize_video(video_id, mode="concise"))
```

**Or launch the dashboard:**

```bash
vidchain-serve        # opens http://localhost:8000
```

## Grounded answers

Pass `return_raw=True` to get the answer together with its evidence:

```python
result = vc.ask("Who enters the room?", video_id=video_id, return_raw=True)

result["answer"]      # the reply
result["grounded"]    # True when evidence backs it
result["confidence"]  # retrieval-quality indicator (0-95), not a truth probability
result["evidence"]    # [{"text": "[12.0s] ...", "timestamp": 12.0, "video_id": "...",
                      #   "modalities": ["visual", "audio"], "relevance": 0.81}, ...]
result["snapshots"]   # base64 frames taken at the cited timestamps
```

You can measure answer quality on your own footage with `vidchain-eval`: it scores timestamp recall, evidence precision and term recall against a benchmark you write.

## How it works

```
                  +--> YOLO + tracker --+
 video --> keyframe filter --> Whisper -+--> fused timeline
                  +--> VLM caption -----+         |
                  +--> OCR --------------+        |
                                                  v
                          +-----------------------+---------------------+
                          v                                             v
                 ChromaDB vector index                      temporal knowledge graph
                                                         (per video + global master)
                          |                                             |
 question --> intent router --> retrieve --> rerank --> graph facts --> LLM
                                                                         |
                                                                         v
                                         answer + timestamped evidence + frame snapshots
```

A router first decides whether a question is a summary, a search within one video, a search across all videos, or plain conversation, and handles each differently.

## Sensors

Each sensor is a composable `Node`. The default pipeline uses the first six, and you can build your own chain.

| Node | What it adds |
| :--- | :--- |
| `AdaptiveKeyframeNode` | Drops near-identical frames to save compute |
| `YoloNode` | Object detection |
| `TrackerNode` | Persistent object IDs and camera motion |
| `WhisperNode` | Speech transcription |
| `LlavaNode` | Scene captions from a vision-language model |
| `OcrNode` | On-screen text such as plates, screens and documents |
| `EmotionNode`, `ActionNode` | Optional behavioral cues |

```python
from vidchain.pipeline import VideoChain
from vidchain.nodes import AdaptiveKeyframeNode, YoloNode, TrackerNode, OcrNode

chain = VideoChain(nodes=[AdaptiveKeyframeNode(), YoloNode(), TrackerNode(), OcrNode()])
video_id = vc.ingest("gate_camera.mp4", chain=chain)
```

## Command-line tools

| Command | Purpose |
| :--- | :--- |
| `vidchain-serve` | API server and web dashboard |
| `vidchain-analyze` | Ingest a video and optionally ask one question from the terminal |
| `vidchain-doctor` | Check dependencies, GPU, storage and local models |
| `vidchain-eval` | Score grounded answers against a benchmark |
| `vidchain-studio` | Native desktop app (`vidchain[studio]`) |
| `vidchain-train` | Train the optional vision classifier |

## Install only what you need

The core install is small. Add the sensors you want:

```bash
pip install vidchain                  # SDK, retrieval, knowledge graph
pip install "vidchain[vision]"        # YOLO, tracking, Ollama VLM
pip install "vidchain[audio]"         # Whisper transcription
pip install "vidchain[ocr]"           # EasyOCR
pip install "vidchain[server]"        # API + dashboard
pip install "vidchain[full]"          # everything
```

Other extras: `emotion`, `studio`, `clip`. The default ingestion pipeline needs `vision`, `audio` and `ocr`.

## Documentation

- [Command-line reference](https://github.com/rahulsiiitm/videochain-python/blob/main/docs/cli.md)
- [Python SDK](https://github.com/rahulsiiitm/videochain-python/blob/main/docs/sdk.md)
- [REST API](https://github.com/rahulsiiitm/videochain-python/blob/main/docs/rest-api.md)
- [Configuration and troubleshooting](https://github.com/rahulsiiitm/videochain-python/blob/main/docs/configuration.md)
- [Changelog](https://github.com/rahulsiiitm/videochain-python/blob/main/CHANGELOG.md)

## Contributing

Issues and pull requests are welcome on [GitHub](https://github.com/rahulsiiitm/videochain-python/issues). For larger changes, please open an issue first to discuss the scope.

## License

MIT. See [LICENSE](https://github.com/rahulsiiitm/videochain-python/blob/main/LICENSE).

Built by [Rahul Sharma](https://github.com/rahulsiiitm), IIIT Manipur.
