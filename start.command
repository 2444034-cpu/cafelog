#!/bin/bash
set -e
cd "$(dirname "$0")"
# 照片要放在 static/images 才能在网页里滑动显示（只在第一次移动）
if [ -d images ] && [ ! -d static/images ]; then mkdir -p static && mv images static/; fi
exec > >(tee run.log) 2>&1
python3 - <<'CHECK'
import socket
for port in (8000, 8501):
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", port)) == 0:
            raise SystemExit(f"Port {port} is already in use. Stop the old CafeLog process first.")
CHECK
python3 -m pip install -r requirements.txt --disable-pip-version-check
python3 -m uvicorn api:app --host 127.0.0.1 --port 8000 &
API_PID=$!
UI_PID=""
cleanup() {
    kill "$API_PID" ${UI_PID:+"$UI_PID"} 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
python3 - <<'READY'
import time
import requests
for attempt in range(40):
    try:
        r = requests.get("http://127.0.0.1:8000/meta", timeout=2)
        if r.status_code == 200:
            break
    except requests.RequestException:
        pass
    time.sleep(1)
else:
    raise SystemExit("FastAPI did not become ready. Check the error above.")
READY
echo "CafeLog: http://localhost:8501"
python3 -m streamlit run app.py --server.headless true --server.port 8501 &
UI_PID=$!
wait "$UI_PID"
