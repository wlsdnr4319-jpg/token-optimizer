import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lang import tr  # noqa: E402
from pricing import PRICES  # noqa: E402

GAP_MIN = 60            # 1시간 캐시가 만료되는 시간
MIN_CONTEXT = 50_000    # 이보다 작은 맥락은 다시 써도 싸서 막지 않는다
# 플러그인으로 설치하면 업데이트 때 지워지지 않는 데이터 폴더에 저장한다
DATA = Path(os.environ.get("CLAUDE_PLUGIN_DATA") or Path(__file__).resolve().parent)
STATE = DATA / ".warned.json"
HANDOFF = DATA / ".handoff.json"   # 프로젝트별로 /clear 뒤에 넘겨줄 내용


def read_state(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def project_key(transcript_path):
    """기록 폴더 이름. cwd 는 대화 중에 바뀔 수 있고, VS Code 와 CLI 는 드라이브 대소문자가 다르다."""
    return Path(transcript_path).parent.name.lower()


def wrap_key(key):
    """wrap 스킬 메모는 막힌 메시지와 따로 둔다: 한쪽을 저장하거나 버려도 다른 쪽이 남는다."""
    return key + ":wrap"


def tail_events(path, tail_bytes=2_000_000):
    """파일 끝부분만 읽어 최근 이벤트부터 돌려준다 (기록 파일은 수백 MB 가 될 수 있음)."""
    if not Path(path).exists():
        return  # 새 세션의 첫 메시지: 기록 파일이 아직 없음 → 막을 이유 없음
    with open(path, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - tail_bytes))
        lines = f.read().decode("utf-8", errors="ignore").splitlines()
    for line in reversed(lines):
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue  # 잘린 첫 줄


def last_response(path):
    for event in tail_events(path):
        if event.get("subtype") == "compact_boundary":
            return None  # 마지막 응답 뒤에 압축됨: 맥락이 이미 줄어 막을 필요 없음
        if event.get("type") == "assistant" and not event.get("isSidechain"):
            return event
    return None


def last_text(path, role):
    """마지막 사용자 요청 또는 Claude 답변의 글. 도구 결과·시스템 안내는 뺀다."""
    for event in tail_events(path):
        if event.get("type") != role or event.get("isSidechain") or event.get("isMeta"):
            continue
        content = event["message"].get("content", "")
        if isinstance(content, list):
            content = "\n".join(c.get("text", "") for c in content if c.get("type") == "text")
        text = re.sub(r"<system-reminder>.*?</system-reminder>", "", content, flags=re.S).strip()
        if text:
            return text
    return ""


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
    warned = read_state(STATE)
    handoff = read_state(HANDOFF)
    key = project_key(hook_input["transcript_path"])
    session = hook_input["session_id"]
    if warned.get(session) == last["timestamp"]:
        if handoff.pop(key, None):   # 그대로 이어 가기로 했으니 넘겨줄 내용은 버린다
            HANDOFF.write_text(json.dumps(handoff), encoding="utf-8")
        return
    warned[session] = last["timestamp"]
    DATA.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(warned), encoding="utf-8")
    handoff[key] = {
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "prompt": hook_input.get("prompt", ""),
        "last_user": last_text(hook_input["transcript_path"], "user"),
        "last_answer": last_text(hook_input["transcript_path"], "assistant"),
    }
    HANDOFF.write_text(json.dumps(handoff), encoding="utf-8")

    p = PRICES.get(last["message"].get("model"), PRICES["claude-opus-5-5"])
    usd = context * p["cw_1h"] / 1e6
    print(json.dumps({
        "decision": "block",
        "reason": tr(
                   f"마지막 응답 후 {gap_min / 60:.1f}시간이 지나 캐시가 만료됐을 가능성이 큽니다. "
                   f"이어서 보내면 맥락 {context:,} 토큰을 다시 저장해 약 ${usd:.2f}가 듭니다. "
                   "/clear 를 입력하면 맥락을 비우고 이 메시지와 직전 대화를 새 세션에 넘겨줍니다. "
                   "맥락이 전부 필요하면 같은 메시지를 다시 보내세요.",
                   f"It has been {gap_min / 60:.1f} hours since the last response, so the cache has probably expired. "
                   f"Continuing rewrites {context:,} tokens of context, about ${usd:.2f}. "
                   "Type /clear to empty the context and hand this message and the last exchange to a new session. "
                   "If you need the full context, send the same message again."),
    }))  # 기본 ensure_ascii=True: 한글을 \uXXXX 로 내보내 인코딩 문제 없음


if __name__ == "__main__":
    main()