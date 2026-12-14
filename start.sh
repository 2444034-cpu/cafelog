#!/usr/bin/env bash
# Railway 用：ROLE=ui 时开 Streamlit 界面，其他时候开 FastAPI 服务器

set -e
cd "$(dirname "$0")"

if [ "$ROLE" = "ui" ]; then
  exec streamlit run app.py \
       --server.port "$PORT" --server.address 0.0.0.0 \
       --server.headless true --browser.gatherUsageStats false
else
  exec uvicorn api:app --host 0.0.0.0 --port "$PORT"
fi
