# Configuration and troubleshooting

## Environment variables

| Variable | When it is needed |
| :--- | :--- |
| `GEMINI_API_KEY` | Only when using a Gemini model, for example `--llm gemini/gemini-2.5-flash` |
| `VIDCHAIN_STORAGE_DIR` | Optional. Where the server stores data. `vidchain-serve --storage-dir` sets this for you |

VidChain talks to models through [LiteLLM](https://docs.litellm.ai/docs/providers), so any provider it supports can replace `--llm` or `--vlm`. Check the LiteLLM docs for the key name your provider expects. Nothing leaves your machine unless you choose a cloud model.

SDK options such as `db_path` and `llm_provider` are listed in the [SDK guide](sdk.md).

## Where data is stored

Under the `db_path` you give `VidChain` (or the server's storage directory):

| Path | Contents |
| :--- | :--- |
| ChromaDB files | Vector index of all ingested videos |
| `knowledge_bases/<video_id>.json` | The video's full timeline, source path and cached summary |
| `knowledge_graphs/graph_<video_id>.json` | Temporal knowledge graph for that video |
| `knowledge_graphs/global_graph.json` | Graph linking entities across all videos |
| `sessions/<id>.json` | Chat sessions and job state (server only) |

Use the same `db_path` for ingesting and querying, otherwise the data will look missing.

## Hardware

An NVIDIA GPU with at least 4 GB of VRAM is recommended (more for larger vision models). Without CUDA, VidChain falls back to the CPU, which works but is much slower, especially for the vision-language model.

## Troubleshooting

Run `vidchain-doctor --profile full` first. It reports missing packages with the command that fixes them.

| Symptom | Likely cause | Fix |
| :--- | :--- | :--- |
| Ingestion fails with "needs optional sensor dependencies" | A sensor extra is not installed | `pip install "vidchain[full]"` or the extra named in the message |
| Answers fail with a connection error | Ollama is not running | Start it with `ollama serve` and check the models are pulled |
| Ingestion is very slow | Running on CPU | Check `nvidia-smi`, and install the CUDA build of PyTorch. For long footage try `vidchain-analyze --fast` |
| `--llm gemini/...` fails with an auth error | Key not set | `export GEMINI_API_KEY="..."` |
| Dashboard shows no videos | Different `db_path` between runs | Point both at the same directory |
| "could not find supporting evidence" | The question is too vague, or the video was not indexed | Ask something more specific, or re-ingest |
| Old `.pkl` graphs are skipped | Pickle loading is disabled for safety | Re-ingest, or set `allow_unsafe_legacy_graph=True` for files you trust |
