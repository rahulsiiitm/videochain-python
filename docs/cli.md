# Command-line reference

All commands are installed with the package. Optional ones need the matching extra.

## `vidchain-serve`

Starts the FastAPI server and the bundled dashboard (`pip install "vidchain[server]"`).

```bash
vidchain-serve
vidchain-serve --host 0.0.0.0 --port 9000 --storage-dir ./vault --no-browser
```

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--host` | `127.0.0.1` | Interface to bind. The API has no authentication, so keep it on localhost unless the network is trusted |
| `--port` | `8000` | Port for the API and dashboard |
| `--storage-dir` | `./vidchain_storage` | Where vectors, graphs, knowledge bases and sessions are stored |
| `--no-browser` | off | Do not open the dashboard automatically |

See the [REST API](rest-api.md) for the endpoints it exposes.

## `vidchain-analyze`

Ingests a video from the terminal, and can answer a single question.

```bash
vidchain-analyze path/to/video.mp4
vidchain-analyze video.mp4 --query "Who is speaking?"
vidchain-analyze video.mp4 --fast
```

| Flag | Description |
| :--- | :--- |
| `--llm <model>` | Reasoning model, any LiteLLM identifier (default `ollama/llama3`) |
| `--vlm <model>` | Ollama vision model for captions (default `moondream`) |
| `--fast` | Use YOLO instead of the VLM. Faster on long footage, less descriptive |
| `--query <text>` | Ask one question after ingestion |
| `--ocr-lang <codes...>` | OCR languages (default `en`) |
| `--emotion` | Add emotion analysis (`vidchain[emotion]`) |
| `--action` | Add action classification |

Using a different model:

```bash
vidchain-analyze video.mp4 --llm "ollama/llama3"                 # local (default)
export GEMINI_API_KEY="your_api_key"
vidchain-analyze video.mp4 --llm "gemini/gemini-2.5-flash"       # cloud, opt-in
vidchain-analyze video.mp4 --vlm "llava:7b"                      # another local VLM
```

## `vidchain-doctor`

Checks that the environment can run VidChain and prints the exact `pip install` fix for anything missing.

```bash
vidchain-doctor --profile local
vidchain-doctor --profile full --json
```

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--profile` | `core` | `core`, `local`, `server` or `full`: which dependency set to check |
| `--storage-dir` | `./vidchain_storage` | Storage location to test for write access |
| `--model <name>` | none | Check that an Ollama model is available. Repeatable |
| `--json` | off | Machine-readable output |

## `vidchain-eval`

Scores grounded answers against a benchmark of your own questions.

```bash
vidchain-eval cases.json --db-path ./vault --output report.json
vidchain-eval cases.json --predictions predictions.json
```

The dataset is JSON with a `cases` list. Each case has an `id` and `question`, and optionally `video_id`, `expected_timestamps`, `expected_terms` and `tolerance_seconds` (default 2.0):

```json
{
  "cases": [
    {
      "id": "door-1",
      "question": "When does the person enter?",
      "video_id": "ab12cd34",
      "expected_timestamps": [12.0],
      "expected_terms": ["door"]
    }
  ]
}
```

Reported per case and as averages: timestamp recall, evidence precision, term recall, whether the answer was grounded, and latency. Use `--db-path` to run the questions live against an existing database, or `--predictions` to score previously saved answers without calling a model.

## Other commands

- `vidchain-studio`: native desktop app that talks to a running `vidchain-serve` (`pip install "vidchain[studio]"`).
- `vidchain-train`: trains the optional vision classifier.
