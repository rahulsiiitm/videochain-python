"""Dependency-light entry point for the optional VidChain server."""

from __future__ import annotations

import argparse
import importlib.util
import os
import threading
import time
import webbrowser


def _open_browser(port: int) -> None:
    time.sleep(2)
    webbrowser.open(f"http://localhost:{port}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Launch the VidChain API and bundled dashboard.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--storage-dir", default="./vidchain_storage")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    missing = [name for name in ("fastapi", "uvicorn") if importlib.util.find_spec(name) is None]
    if missing:
        parser.error('server dependencies are missing; run: pip install "vidchain[server]"')

    os.environ["VIDCHAIN_STORAGE_DIR"] = args.storage_dir
    from vidchain import __version__
    import uvicorn

    print(f"IRIS Intelligence Suite v{__version__}")
    print(f"Portal : http://{args.host}:{args.port}")
    print(f"Storage: {os.path.abspath(args.storage_dir)}")
    if not args.no_browser:
        threading.Thread(target=_open_browser, args=(args.port,), daemon=True).start()
    uvicorn.run("vidchain.serve:app", host=args.host, port=args.port, reload=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
