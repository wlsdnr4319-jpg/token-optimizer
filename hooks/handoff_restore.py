"""SessionStart hook(clear·startup): stale_cache_guard 가 막으면서 저장한 내용을 새 세션에 한 번 넣어 준다."""
import json
import sys
from datetime import datetime, timedelta, timezone

from stale_cache_guard import HANDOFF, project_key, read_state, tr

MAX_AGE = timedelta(minutes=30)   # 오래된 것은 다른 일일 가능성이 커서 버린다


def cut(text, n):
    return text if len(text) <= n else text[:n] + tr(" …(잘림)", " …(truncated)")


def main():
    hook_input = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    handoff = read_state(HANDOFF)
    h = handoff.pop(project_key(hook_input["transcript_path"]), None)
    if h is None:
        return
    HANDOFF.write_text(json.dumps(handoff), encoding="utf-8")
    if datetime.now(timezone.utc) - datetime.fromisoformat(h["saved_at"]) > MAX_AGE:
        return

    # hook 이 넣는 글은 10,000자 제한
    out = {"hookEventName": "SessionStart", "additionalContext": tr(
        "직전 세션은 캐시가 만료돼 비웠고, 아래는 그 세션에서 자동으로 넘어온 내용이다. "
        "사용자가 '계속'이라고 하거나 같은 요청을 보내면 [막힌 메시지]를 이어서 처리한다. "
        "관련 작업 기록 문서가 있으면 먼저 읽고, 여기 없는 내용은 추측하지 말고 묻는다. "
        "사용자가 다른 일을 요청하면 이 내용은 무시한다.\n\n"
        f"[막힌 메시지]\n{cut(h['prompt'], 4000)}\n\n"
        f"[직전 사용자 요청]\n{cut(h['last_user'], 800)}\n\n"
        f"[직전 Claude 답변]\n{cut(h['last_answer'], 2500)}",
        "The previous session was cleared because its cache had expired. The text below was handed over from it automatically. "
        "If the user says 'continue' or sends the same request, carry on with the [Blocked message]. "
        "If there are related work notes, read them first. Do not guess at anything missing here; ask. "
        "If the user asks for something else, ignore this. Reply in the user's language.\n\n"
        f"[Blocked message]\n{cut(h['prompt'], 4000)}\n\n"
        f"[Last user request]\n{cut(h['last_user'], 800)}\n\n"
        f"[Last Claude answer]\n{cut(h['last_answer'], 2500)}")}
    print(json.dumps({"hookSpecificOutput": out}))


if __name__ == "__main__":
    main()
