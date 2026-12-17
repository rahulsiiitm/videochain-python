"""Offline and live evaluation utilities for grounded VidChain responses."""

from __future__ import annotations

import argparse
import json
import statistics
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping


@dataclass(frozen=True)
class EvalCase:
    id: str
    question: str
    video_id: str | None = None
    expected_timestamps: tuple[float, ...] = ()
    expected_terms: tuple[str, ...] = ()
    tolerance_seconds: float = 2.0


def load_cases(path: str | Path) -> list[EvalCase]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    raw_cases = payload.get("cases", payload) if isinstance(payload, dict) else payload
    return [
        EvalCase(
            id=str(item["id"]),
            question=str(item["question"]),
            video_id=item.get("video_id"),
            expected_timestamps=tuple(float(value) for value in item.get("expected_timestamps", [])),
            expected_terms=tuple(str(value) for value in item.get("expected_terms", [])),
            tolerance_seconds=float(item.get("tolerance_seconds", 2.0)),
        )
        for item in raw_cases
    ]


def _evidence_timestamps(prediction: Mapping[str, Any]) -> list[float]:
    timestamps = []
    for item in prediction.get("evidence", []) or []:
        try:
            timestamps.append(float(item["timestamp"]))
        except (KeyError, TypeError, ValueError):
            continue
    return timestamps


def score_case(case: EvalCase, prediction: Mapping[str, Any]) -> dict[str, Any]:
    predicted_timestamps = _evidence_timestamps(prediction)
    matched_expected = sum(
        any(abs(expected - actual) <= case.tolerance_seconds for actual in predicted_timestamps)
        for expected in case.expected_timestamps
    )
    matched_predictions = sum(
        any(abs(actual - expected) <= case.tolerance_seconds for expected in case.expected_timestamps)
        for actual in predicted_timestamps
    )
    timestamp_recall = (
        matched_expected / len(case.expected_timestamps) if case.expected_timestamps else 1.0
    )
    evidence_precision = (
        matched_predictions / len(predicted_timestamps)
        if predicted_timestamps
        else (1.0 if not case.expected_timestamps else 0.0)
    )

    answer = str(prediction.get("answer", "")).lower()
    matched_terms = sum(term.lower() in answer for term in case.expected_terms)
    term_recall = matched_terms / len(case.expected_terms) if case.expected_terms else 1.0
    grounded = bool(prediction.get("grounded", predicted_timestamps))
    return {
        "id": case.id,
        "timestamp_recall": round(timestamp_recall, 4),
        "evidence_precision": round(evidence_precision, 4),
        "term_recall": round(term_recall, 4),
        "grounded": grounded,
        "latency_seconds": float(prediction.get("latency_seconds", 0.0) or 0.0),
    }


def evaluate_predictions(
    cases: Iterable[EvalCase], predictions: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    case_scores = [
        score_case(case, predictions.get(case.id, {"answer": "", "evidence": [], "grounded": False}))
        for case in cases
    ]
    if not case_scores:
        return {"cases": [], "summary": {"case_count": 0}}

    summary = {
        "case_count": len(case_scores),
        "timestamp_recall": round(statistics.fmean(x["timestamp_recall"] for x in case_scores), 4),
        "evidence_precision": round(
            statistics.fmean(x["evidence_precision"] for x in case_scores), 4
        ),
        "term_recall": round(statistics.fmean(x["term_recall"] for x in case_scores), 4),
        "grounded_rate": round(statistics.fmean(float(x["grounded"]) for x in case_scores), 4),
        "mean_latency_seconds": round(
            statistics.fmean(x["latency_seconds"] for x in case_scores), 4
        ),
    }
    return {"cases": case_scores, "summary": summary}


def run_benchmark(
    cases: Iterable[EvalCase],
    ask: Callable[..., Mapping[str, Any]],
) -> dict[str, Mapping[str, Any]]:
    predictions: dict[str, Mapping[str, Any]] = {}
    for case in cases:
        started = time.perf_counter()
        result = dict(ask(case.question, video_id=case.video_id, return_raw=True))
        result["latency_seconds"] = time.perf_counter() - started
        predictions[case.id] = result
    return predictions


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate VidChain evidence and answer quality.")
    parser.add_argument("dataset", help="JSON benchmark containing a cases list")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--predictions", help="Previously generated prediction JSON")
    source.add_argument("--db-path", help="Run cases against an existing VidChain database")
    parser.add_argument("--llm", default="ollama/llama3")
    parser.add_argument("--output", help="Write the complete report as JSON")
    args = parser.parse_args()

    cases = load_cases(args.dataset)
    if args.predictions:
        raw = json.loads(Path(args.predictions).read_text(encoding="utf-8"))
        predictions = raw.get("predictions", raw)
    else:
        from vidchain import VidChain

        client = VidChain(db_path=args.db_path, llm_provider=args.llm, verbose=False)
        predictions = run_benchmark(cases, client.ask)

    report = evaluate_predictions(cases, predictions)
    rendered = json.dumps(
        {"dataset": str(args.dataset), "predictions": predictions, **report},
        indent=2,
    )
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
