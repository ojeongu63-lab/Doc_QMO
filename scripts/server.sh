#!/usr/bin/env bash
# 문서 지도 뷰어 서버 켜기·끄기·상태
#   scripts/server.sh start   켜기 (터미널을 닫아도 계속 돈다)
#   scripts/server.sh stop    끄기
#   scripts/server.sh status  상태
#   scripts/server.sh restart 다시 켜기 (파이썬 코드를 고쳤을 때. 뷰어·설정만 고쳤으면 새로고침으로 충분)
set -u
cd "$(dirname "$0")/.."
# 저장소에 넣지 않는 서버 설정(.qmo.env — 견본은 .qmo.env.example). 사내 LLM 주소가 없으면 오탈자 검사와 의견서 '에이전트로 쓰기'만 안 된다
if [ -f .qmo.env ]; then set -a; . ./.qmo.env; set +a; fi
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
  *) echo "쓰는 법: $0 start|stop|restart|status"; exit 2 ;;
esac
