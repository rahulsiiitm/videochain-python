# VidChain: Comparison with Related Work

Checked against the VidChain v1.1.1 code and the cited papers on 2026-12-24. Paper descriptions are based on their abstracts. VidChain has not been benchmarked against any of these systems, so nothing below is a performance claim.

## Design comparison

| # | Area | Related work | What the cited work does | What VidChain does |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Text from sensors** | [Video-RAG (2024)](https://arxiv.org/abs/2411.13093) | Extracts audio, on-screen text and object detections with open-source tools, then gives them to a video-language model alongside the video frames. | Follows the same general idea, with VLM captions added. The answering LLM receives text only, not frames. |
| **2** | **Frame selection** | [E-VRAG (2025)](https://arxiv.org/abs/2508.01546) | Filters frames according to the query, then scores them with a lightweight VLM. | Filters frames once at ingestion, without knowing the query. A frame is kept when its blurred pixel difference from the last kept frame passes a fixed threshold. |
| **3** | **Knowledge graph** | [GraphRAG (2024)](https://arxiv.org/abs/2404.16130), [code](https://github.com/microsoft/graphrag) | Uses an LLM to build an entity graph and pre-generates summaries for communities of related entities. | Builds a NetworkX graph with fixed rules from detections, tracks, on-screen text and camera motion. It has no community summaries. Graph facts are added to the LLM prompt and do not change which events are retrieved. |
| **4** | **Long videos** | [MovieChat (2023)](https://arxiv.org/abs/2307.16449) | Uses a memory mechanism, based on the Atkinson-Shiffrin model, with transformer tokens as the carriers of memory. | Summarizes the text event log with recursive map-reduce. |
| **5** | **Query handling** | [VideoExplorer (2025)](https://arxiv.org/abs/2506.10821), first released as VideoDeepResearch | Iteratively forms sub-questions, locates relevant moments and continues until it reaches an answer. | An LLM picks one of four routes (summary, search in one video, search across videos, conversation). Search does a single retrieval pass. |

## Known limits of the cross-video graph

- Entities are matched by label only. "person #1" in two unrelated videos becomes one entity, so the graph does not re-identify the same person across videos.
- Deleting a video can also remove entities that other videos share with it from the cross-video graph.
