"""두 번째 터미널에서 실행. 새 상담이 시작되면 새 로그를 따라간다."""

import json
import time
import config


def show(row):
    event = row["event"]
    values = {k: v for k, v in row.items() if k not in ("event", "time", "call_id")}
    title = {
        "start": "상담 시작",
        "mcp_connected": "MCP 연결",
        "analysis": "감정 분석",
        "tool_start": "도구 요청",
        "tool_end": "도구 응답",
        "retrieval": "검색 조항",
        "mcp_result": "시스템 조회·처리",
        "research": "근거 종합",
        "write": "응대 작성",
        "paused": "고객 승인 대기",
        "approval": "고객 결정",
        "finish": "처리 결과",
        "node": "경로",
        "session_closed": "상담 종료",
    }.get(event, event)
    detail = "   ".join(f"{key}={value}" for key, value in values.items())
    return f"{row['time'][11:19]}  [{title}] {detail}"


def main():
    root = config.ROOT / "results"
    path = None
    pos = 0
    print("유니 로그 대기 중입니다. 종료하려면 Ctrl+C를 누르세요.", flush=True)
    while True:
        last = max(root.glob("*.jsonl"), key=lambda f: f.stat().st_mtime_ns, default=None)
        if last is not None:
            if path != last:
                path, pos = last, 0
                print("\n", path.name, flush=True)
            with path.open(encoding="utf8") as stream:
                stream.seek(pos)
                while (line := stream.readline()) and line.endswith("\n"):
                    pos = stream.tell()
                    try:
                        print(show(json.loads(line)), flush=True)
                    except (ValueError, KeyError):
                        print("[읽기 오류] 해당 줄을 건너뜁니다.")
        time.sleep(0.4)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n로그 표시를 종료합니다.")
