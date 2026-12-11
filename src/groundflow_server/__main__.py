"""Run the local API server:  python -m groundflow_server [--host 127.0.0.1] [--port 8000]"""
import argparse

import uvicorn


def main():
    ap = argparse.ArgumentParser(prog="groundflow-server")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--reload", action="store_true", help="auto-reload on code changes (development)")
    a = ap.parse_args()
    print(f"GroundFlow Pro API on http://{a.host}:{a.port}  (interactive docs: http://{a.host}:{a.port}/docs)")
    uvicorn.run("groundflow_server.app:app", host=a.host, port=a.port, reload=a.reload)


if __name__ == "__main__":
    main()
