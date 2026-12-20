# REST API

Started by `vidchain-serve` (see the [CLI reference](cli.md)). Interactive docs are served at `/docs`.

The API has no authentication and `/api/ingest` reads any file path on the server. Bind it to localhost, or put it behind your own access control, before exposing it.

## Sessions and jobs

A session holds a chat history, one video and the state of one background job. Ingestion and queries run as jobs, and a session runs one job at a time (a second request gets `409`).

Job states: `idle`, `queued`, `running`, `cancelling`, `completed`, `failed`, `interrupted`. A job still running when the server restarts is marked `interrupted`.

## Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Server status, version and indexed video ids |
| `GET` | `/api/sessions` | List sessions |
| `POST` | `/api/sessions` | Create a session. Body: `{"title": "..."}` |
| `GET` | `/api/sessions/{id}` | Full session with messages |
| `PATCH` | `/api/sessions/{id}` | Rename. Body: `{"title": "..."}` |
| `DELETE` | `/api/sessions/{id}` | Delete the session **and the data of its video** |
| `POST` | `/api/ingest` | Start ingestion. Body: `{"video_source": "path", "video_id": null, "session_id": null}` |
| `POST` | `/api/sessions/{id}/resume` | Retry a failed or interrupted ingestion |
| `POST` | `/api/sessions/{id}/interrupt` | Cancel the running job |
| `POST` | `/api/query` | Ask a question. Body: `{"query": "...", "video_id": null, "session_id": null}` |
| `GET` | `/api/sessions/{id}/status` | Current job state plus hardware telemetry |
| `GET` | `/api/sessions/{id}/events` | Server-Sent Events stream of job state changes |
| `GET` | `/api/knowledge/{video_id}` | Stored timeline and metadata for a video |
| `GET` | `/api/media-stream?path=...` | Stream a video that is registered to a saved session |

### Query response

```json
{
  "response": "The person enters at 12s...",
  "session_id": "a1b2c3d4",
  "confidence": 78,
  "grounded": true,
  "evidence": [{"text": "[12.0s] ...", "timestamp": 12.0, "video_id": "ab12cd34",
                "modalities": ["visual"], "relevance": 0.81}],
  "snapshots": [{"timestamp": 12.0, "data": "<base64 jpeg>"}],
  "telemetry": {}
}
```

Failures return a non-2xx status with `{"response": "...", "status": "error", "detail": "..."}`. Streaming answers are not supported yet, so `"stream": true` returns `400`.

Ingestion is asynchronous: `/api/ingest` returns immediately with a `session_id` and `video_id`. Follow progress with the status or events endpoint.
