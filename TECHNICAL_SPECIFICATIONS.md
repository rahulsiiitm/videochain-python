# VidChain: Technical Specifications (v1.1.1)

## 1. Engine Core
- **Pipeline**: Nodes run one after another on each sampled frame. The default pipeline samples every 15th frame.
- **Keyframing**: A sampled frame is kept when at least 5% of its pixels differ from the last kept frame, after Gaussian blur. The threshold is fixed, not adaptive.
- **VLM**: Moondream through Ollama by default. Any Ollama vision model can be selected with `--vlm`.
- **Speech, text and objects**: Whisper `base`, EasyOCR and YOLOv8n with tracking.
- **Retrieval**: ChromaDB vector search with a cross-encoder reranker. Facts from a NetworkX temporal knowledge graph are added to the LLM prompt.
- **Intent routing**: An LLM classifies each query as video summary, video search, global search or conversation. If the call fails, video search is used.
- **Storage**: One knowledge base and one graph per video, both JSON, plus a graph shared by all videos. Legacy `.pkl` graphs load only with `allow_unsafe_legacy_graph=True`.
- **Snapshots**: When the source video is available, search answers include up to three frames, taken from the earliest retrieved moments.
- **Summary timeouts**: 300 seconds for each map call and the final polish, 900 seconds for each reduce call.

## 2. Web Dashboard
- **Framework**: Next.js 16 (App Router), exported as static files and served by FastAPI.
- **Styling**: Tailwind CSS 4 and Framer Motion.
- **Media**: Videos are served with FastAPI `FileResponse`, only for paths registered to a saved session.
- **Sessions**: Chat history and job state are saved as JSON. Interrupted or failed ingestion can be restarted from the saved source path.
- **Telemetry**: CPU, GPU and VRAM load, sampled with psutil and [NVML](https://developer.nvidia.com/management-library-nvml).

## 3. Hardware
- **Development machine**: Windows 11, 16 GB RAM, NVIDIA RTX 3050 Laptop GPU with 4 GB VRAM.
- PyTorch models use CUDA when it is available and the CPU otherwise.
- Minimum and recommended hardware have not been measured.

## 4. Release History
See [CHANGELOG.md](CHANGELOG.md).
