import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pricing import PRICES  # noqa: E402

GAP_MIN = 60            # 1시간 캐시가 만료되는 시간
MIN_CONTEXT = 50_000    # 이보다 작은 맥락은 다시 써도 싸서 막지 않는다
STATE = Path(__file__).resolve().parent / ".warned.json"


def last_response(path, tail_bytes=2_000_000):
    if not Path(path).exists():
        return None  # 새 세션의 첫 메시지: 기록 파일이 아직 없음 → 막을 이유 없음
    """파일 끝부분만 읽어 마지막 메인 응답을 찾는다 (기록 파일은 수백 MB 가 될 수 있음)."""
    with open(path, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - tail_bytes))
        lines = f.read().decode("utf-8", errors="ignore").splitlines()
    for line in reversed(lines):
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue  # 잘린 첫 줄
        if event.get("subtype") == "compact_boundary":
            return None  # 마지막 응답 뒤에 압축됨: 맥락이 이미 줄어 막을 필요 없음
        if event.get("type") == "assistant" and not event.get("isSidechain"):
            return event
    return None


def main():
    hook_input = json.loads(sys.stdin.buffer.read().decode("utf-8"))  # 윈도우 기본 인코딩(cp949) 피하기
    last = last_response(hook_input["transcript_path"])
    if last is None:
        return

    ts = datetime.fromisoformat(last["timestamp"].replace("Z", "+00:00"))
    gap_min = (datetime.now(timezone.utc) - ts).total_seconds() / 60
    usage = last["message"].get("usage", {})
    context = (usage.get("input_tokens", 0) + usage.get("cache_creation_input_tokens", 0)
               + usage.get("cache_read_input_tokens", 0))
    if gap_min < GAP_MIN or context < MIN_CONTEXT:
        return

    # 같은 공백에 대해 한 번만 막는다: 다시 보내면 통과
    warned = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    session = hook_input["session_id"]
    if warned.get(session) == last["timestamp"]:
        return
    warned[session] = last["timestamp"]
    STATE.write_text(json.dumps(warned), encoding="utf-8")

    p = PRICES.get(last["message"].get("model"), PRICES["claude-opus-5-5"])
    usd = context * p["cw_1h"] / 1e6
    print(json.dumps({
        "decision": "block",
        "reason": (f"마지막 응답 후 {gap_min / 60:.1f}시간이 지나 캐시가 만료됐을 가능성이 큽니다. "
                   f"이어서 보내면 맥락 {context:,} 토큰을 다시 저장해 약 ${usd:.2f}가 듭니다. "
                   "작업 문서를 갱신해 뒀다면 새 세션에서 시작하세요. "
                   "그래도 이어 하려면 같은 메시지를 다시 보내세요."),
    }))  # 기본 ensure_ascii=True: 한글을 \uXXXX 로 내보내 인코딩 문제 없음


if __name__ == "__main__":
    main()