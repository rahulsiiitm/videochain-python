"""Environment diagnostics for VidChain installations."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import shutil
import tempfile
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


CORE_MODULES = {
    "cv2": "opencv-python",
    "torch": "torch",
    "sentence_transformers": "sentence-transformers",
    "chromadb": "chromadb",
    "litellm": "litellm",
    "networkx": "networkx",
    "psutil": "psutil",
}
LOCAL_MODULES = {
    "ultralytics": "vidchain[vision]",
    "torchvision": "vidchain[vision]",
    "ollama": "vidchain[vision]",
    "whisper": "vidchain[audio]",
    "moviepy": "vidchain[audio]",
    "imageio_ffmpeg": "vidchain[audio]",
    "easyocr": "vidchain[ocr]",
}
SERVER_MODULES = {
    "fastapi": "vidchain[server]",
    "uvicorn": "vidchain[server]",
}
FULL_MODULES = {
    "deepface": "vidchain[emotion]",
    "customtkinter": "vidchain[studio]",
    "transformers": "vidchain[clip]",
}
PROFILES = {
    "core": CORE_MODULES,
    "local": {**CORE_MODULES, **LOCAL_MODULES},
    "server": {**CORE_MODULES, **SERVER_MODULES},
    "full": {**CORE_MODULES, **LOCAL_MODULES, **SERVER_MODULES, **FULL_MODULES},
}


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str
    fix: str | None = None


def _module_checks(modules: dict[str, str]) -> list[Check]:
    checks = []
    for module, install_target in modules.items():
        available = importlib.util.find_spec(module) is not None
        checks.append(
            Check(
                name=f"python:{module}",
                status="pass" if available else "fail",
                detail="available" if available else "missing",
                fix=None if available else f'pip install "{install_target}"',
            )
        )
    return checks


def _storage_check(storage_dir: str) -> Check:
    target = Path(storage_dir).expanduser().resolve()
    try:
        target.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target, prefix=".vidchain-doctor-", delete=True):
            pass
        return Check("storage", "pass", f"writable: {target}")
    except OSError as exc:
        return Check("storage", "fail", str(exc), f"Choose a writable --storage-dir (current: {target})")


def _cuda_check() -> Check:
    if importlib.util.find_spec("torch") is None:
        return Check("cuda", "warn", "PyTorch unavailable; CUDA could not be checked")
    try:
        import torch

        if torch.cuda.is_available():
            return Check("cuda", "pass", torch.cuda.get_device_name(0))
        return Check("cuda", "warn", "not detected; CPU fallback will be used")
    except Exception as exc:
        return Check("cuda", "warn", f"check failed: {exc}")


def _ffmpeg_check(required: bool) -> Check:
    executable = shutil.which("ffmpeg")
    if executable:
        return Check("ffmpeg", "pass", executable)
    if importlib.util.find_spec("imageio_ffmpeg") is not None:
        try:
            import imageio_ffmpeg

            return Check("ffmpeg", "pass", imageio_ffmpeg.get_ffmpeg_exe())
        except Exception as exc:
            return Check("ffmpeg", "fail" if required else "warn", f"bundled lookup failed: {exc}")
    return Check(
        "ffmpeg",
        "fail" if required else "warn",
        "not found",
        'pip install "vidchain[audio]"',
    )


def _ollama_checks(required: bool, models: Iterable[str]) -> list[Check]:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2) as response:
            payload = json.load(response)
    except (OSError, ValueError, urllib.error.URLError) as exc:
        return [
            Check(
                "ollama-service",
                "fail" if required else "warn",
                f"unreachable: {exc}",
                "Start Ollama with: ollama serve",
            )
        ]

    checks = [Check("ollama-service", "pass", "reachable at 127.0.0.1:11434")]
    installed = {
        str(item.get("name") or item.get("model") or "").split(":", 1)[0]
        for item in payload.get("models", [])
    }
    for model in models:
        present = model.split(":", 1)[0] in installed
        checks.append(
            Check(
                f"ollama-model:{model}",
                "pass" if present else ("fail" if required else "warn"),
                "installed" if present else "missing",
                None if present else f"ollama pull {model}",
            )
        )
    return checks


def run_checks(
    profile: str = "core",
    storage_dir: str = "./vidchain_storage",
    models: Iterable[str] = ("moondream", "llama3"),
) -> list[Check]:
    if profile not in PROFILES:
        raise ValueError(f"unknown profile: {profile}")

    checks = [
        Check(
            "python",
            "pass" if tuple(map(int, platform.python_version_tuple()[:2])) >= (3, 11) else "fail",
            platform.python_version(),
            None if tuple(map(int, platform.python_version_tuple()[:2])) >= (3, 11) else "Install Python 3.11+",
        ),
        *_module_checks(PROFILES[profile]),
        _storage_check(storage_dir),
        _cuda_check(),
    ]
    needs_local = profile in {"local", "full"}
    checks.append(_ffmpeg_check(required=needs_local))
    checks.extend(_ollama_checks(required=needs_local, models=models))
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a VidChain installation.")
    parser.add_argument("--profile", choices=sorted(PROFILES), default="core")
    parser.add_argument("--storage-dir", default="./vidchain_storage")
    parser.add_argument("--model", action="append", dest="models")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()

    checks = run_checks(
        profile=args.profile,
        storage_dir=args.storage_dir,
        models=args.models or ("moondream", "llama3"),
    )
    if args.as_json:
        print(json.dumps({"profile": args.profile, "checks": [asdict(check) for check in checks]}, indent=2))
    else:
        for check in checks:
            marker = {"pass": "PASS", "warn": "WARN", "fail": "FAIL"}[check.status]
            print(f"[{marker}] {check.name}: {check.detail}")
            if check.fix:
                print(f"       fix: {check.fix}")

    return 1 if any(check.status == "fail" for check in checks) else 0


if __name__ == "__main__":
    raise SystemExit(main())
