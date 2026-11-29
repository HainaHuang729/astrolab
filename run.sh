#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

if [[ ! -x ".venv/bin/uvicorn" ]]; then
  echo "未找到 .venv，正在初始化虚拟环境..."
  python3 -m venv --system-site-packages .venv
  .venv/bin/pip install -r requirements.txt
fi

HOST="127.0.0.1"
PORT="${ASTROLAB_PORT:-$(.venv/bin/python -c '
import socket
for p in range(8766, 8800):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", p)) != 0:
            print(p)
            break
')}"
URL="http://${HOST}:${PORT}"

.venv/bin/uvicorn backend.main:app --host "$HOST" --port "$PORT" &
SERVER_PID=$!

cleanup() {
  if kill -0 "$SERVER_PID" 2>/dev/null; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

for _ in $(seq 1 40); do
  if curl -sf "${URL}/api/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.25
done

echo "AstroLab 已启动: ${URL}"
if command -v open >/dev/null 2>&1; then
  open "$URL"
fi

wait "$SERVER_PID"
