#!/usr/bin/env bash
# 문서 지도 뷰어 서버 켜기·끄기·상태
#   scripts/server.sh start   켜기 (터미널을 닫아도 계속 돈다)
#   scripts/server.sh stop    끄기
#   scripts/server.sh status  상태
#   scripts/server.sh restart 다시 켜기 (파이썬 코드·config.toml·.qmo.env 를 고쳤을 때. 화면(viewer/ 의 js·css)만 고쳤으면 브라우저 새로고침으로 충분)
#   scripts/server.sh port    이 스크립트가 쓸 포트
set -u
cd "$(dirname "$0")/.."
# 서버 설정(.qmo.env — 견본은 .qmo.env.example)은 서버(qmo serve)가 켜질 때 스스로 읽는다. 여기서는 포트만 본다:
# 켤 때 준 QMO_PORT(예: QMO_PORT=8601 scripts/server.sh start) → .qmo.env 의 QMO_PORT → 8600
if [ -z "${QMO_PORT:-}" ] && [ -f .qmo.env ]; then
  # 서버(python-dotenv)와 같게: 첫 줄 BOM·줄 끝 CR 을 떼고, 값 뒤의 ' # 메모' 를 떼고, 따옴표·공백을 뗀다
  QMO_PORT=$(sed '1s/^\xEF\xBB\xBF//' .qmo.env | tr -d '\r' | grep -E '^[[:space:]]*(export[[:space:]]+)?QMO_PORT[[:space:]]*=' | tail -1 \
    | cut -d= -f2- | sed -E 's/[[:space:]]+#.*$//' | tr -d ' "'"'"'')
fi
PORT="${QMO_PORT:-8600}"
LOG=out/serve.log
pids() { pgrep -f "qmo serve --port $PORT" ; }
case "${1:-status}" in
  start)
    if pids >/dev/null; then echo "이미 켜져 있습니다: http://$(hostname -I | awk '{print $1}'):$PORT/"; exit 0; fi
    mkdir -p out
    setsid nohup env -u VIRTUAL_ENV uv run qmo serve --port "$PORT" >"$LOG" 2>&1 </dev/null &
    for _ in $(seq 20); do curl -s -m 1 "http://127.0.0.1:$PORT/healthz" >/dev/null && break; sleep 0.3; done
    if curl -s -m 2 "http://127.0.0.1:$PORT/healthz" >/dev/null; then echo "켰습니다: http://$(hostname -I | awk '{print $1}'):$PORT/"
    else echo "켜지 못했습니다. $LOG 를 보세요."; exit 1; fi ;;
  stop)
    if pids >/dev/null; then pkill -f "qmo serve --port $PORT"; echo "껐습니다."; else echo "꺼져 있습니다."; fi ;;
  restart) "$0" stop; sleep 1; "$0" start ;;
  status)
    if curl -s -m 2 "http://127.0.0.1:$PORT/healthz" >/dev/null; then echo "켜져 있습니다: http://$(hostname -I | awk '{print $1}'):$PORT/"
    else echo "꺼져 있습니다."; fi ;;
  port) echo "$PORT" ;;
  *) echo "쓰는 법: $0 start|stop|restart|status|port"; exit 2 ;;
esac
