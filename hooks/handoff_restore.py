"""SessionStart hook(clear·startup): 막힌 메시지(stale_cache_guard)와 작업 메모(wrap 스킬)를 새 세션에 한 번 넣어 준다."""
import json
import sys
from datetime import datetime, timedelta, timezone

from stale_cache_guard import HANDOFF, project_key, read_state, tr, wrap_key

MAX_AGE = timedelta(minutes=30)   # 오래된 것은 다른 일일 가능성이 커서 버린다
WRAP_MAX_AGE = timedelta(days=7)  # 직접 남긴 메모는 며칠 뒤에 돌아와도 쓸 수 있게 둔다


def cut(text, n):
    return text if len(text) <= n else text[:n] + tr(" …(잘림)", " …(truncated)")


def fresh(entry, max_age):
    return entry and datetime.now(timezone.utc) - datetime.fromisoformat(entry["saved_at"]) <= max_age


def blocked_text(h, short):
    """short: 작업 메모와 함께 넣을 때는 10,000자 제한에 맞춰 더 줄인다."""
    prompt, answer = cut(h["prompt"], 2500 if short else 4000), cut(h["last_answer"], 1500 if short else 2500)
    return tr(
        "직전 세션은 캐시가 만료돼 비웠고, 아래는 그 세션에서 자동으로 넘어온 내용이다. "
        "사용자가 '계속'이라고 하거나 같은 요청을 보내면 [막힌 메시지]를 이어서 처리한다. "
        "관련 작업 기록 문서가 있으면 먼저 읽고, 여기 없는 내용은 추측하지 말고 묻는다. "
        "사용자가 다른 일을 요청하면 이 내용은 무시한다.\n\n"
        f"[막힌 메시지]\n{prompt}\n\n"
        f"[직전 사용자 요청]\n{cut(h['last_user'], 800)}\n\n"
        f"[직전 Claude 답변]\n{answer}",
        "The previous session was cleared because its cache had expired. The text below was handed over from it automatically. "
        "If the user says 'continue' or sends the same request, carry on with the [Blocked message]. "
        "If there are related work notes, read them first. Do not guess at anything missing here; ask. "
        "If the user asks for something else, ignore this. Reply in the user's language.\n\n"
        f"[Blocked message]\n{prompt}\n\n"
        f"[Last user request]\n{cut(h['last_user'], 800)}\n\n"
        f"[Last Claude answer]\n{answer}")


def wrap_text(w):
    saved = datetime.fromisoformat(w["saved_at"]).astimezone().strftime("%Y-%m-%d %H:%M")
    return tr(
        f"아래는 사용자가 이전 세션을 매듭지으며({saved}) 남긴 작업 메모다. "
        "사용자가 '계속'이라고 하면 [다음 할 일]부터 이어 간다. 이미 정한 결정은 다시 묻지 않는다. "
        "메모 뒤에 파일이 바뀌었을 수 있으니 고치기 전에 확인하고, 메모에 없는 내용은 추측하지 말고 묻는다. "
        "사용자가 다른 일을 요청하면 이 메모는 무시한다.\n\n"
        f"[작업 메모]\n{w['note']}",
        f"Below is the work note the user left when wrapping up an earlier session ({saved}). "
        "If the user says 'continue', carry on from [Next]. Do not reopen decisions already made. "
        "Files may have changed since, so check before editing. Do not guess at anything missing here; ask. "
        "If the user asks for something else, ignore this note. Reply in the user's language.\n\n"
        f"[Work note]\n{w['note']}")


def main():
    hook_input = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    handoff = read_state(HANDOFF)
    key = project_key(hook_input["transcript_path"])
    blocked, wrap = handoff.pop(key, None), handoff.pop(wrap_key(key), None)
    if blocked is None and wrap is None:
        return
    HANDOFF.write_text(json.dumps(handoff), encoding="utf-8")

    parts = []
    if fresh(wrap, WRAP_MAX_AGE):
        parts.append(wrap_text(wrap))
    if fresh(blocked, MAX_AGE):
        parts.append(blocked_text(blocked, short=bool(parts)))
    if parts:   # hook 이 넣는 글은 10,000자 제한
        out = {"hookEventName": "SessionStart", "additionalContext": "\n\n".join(parts)}
        print(json.dumps({"hookSpecificOutput": out}))


if __name__ == "__main__":
    main()
