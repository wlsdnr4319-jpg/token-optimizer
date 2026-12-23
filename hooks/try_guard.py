# 하루 전 응답이 있는 가짜 기록으로 차단 → /clear 이어받기, 차단 → 다시 보내기, wrap 메모 저장 → 이어받기를 시험한다
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

HOOKS = Path(__file__).resolve().parent


def run(lang, script, **hook_input):
    out = subprocess.run([sys.executable, str(HOOKS / script)], input=json.dumps(hook_input).encode("utf-8"),
                         capture_output=True, check=True, env={**os.environ, "CLAUDE_PLUGIN_DATA": str(Path(d) / "data"),
                              "TOKEN_OPTIMIZER_LANG": lang})
    text = out.stdout.decode("utf-8").strip()
    return json.loads(text) if text else None


for lang in ("ko", "en"):
    with tempfile.TemporaryDirectory(prefix="try-guard-") as d:   # 상태 파일도 여기에 둬서 실제 기록과 안 섞임
        fake = Path(d) / "fake.jsonl"
        old = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat().replace("+00:00", "Z")
        events = [
            {"type": "user", "timestamp": old, "message": {"content": "직전 요청"}},
            {"type": "assistant", "timestamp": old, "message": {
                "model": "claude-opus-5-5", "content": [{"type": "text", "text": "직전 답변"}],
                "usage": {"input_tokens": 2, "cache_creation_input_tokens": 600, "cache_read_input_tokens": 190000}}},
            {"type": "user", "timestamp": old, "message": {"content": [{"type": "tool_result", "content": "도구 결과"}]}},
        ]
        fake.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
        new = str(Path(d) / "new.jsonl")

        def send(session, prompt="막힌 메시지 본문"):
            return run(lang, "stale_cache_guard.py", session_id=session, transcript_path=str(fake), prompt=prompt)

        def start(source):
            return run(lang, "handoff_restore.py", session_id="new", transcript_path=new, source=source)

        blocked = send(f"{d}-a")
        assert blocked["decision"] == "block"
        print(blocked["reason"])
        assert any("가" <= ch <= "힣" for ch in blocked["reason"]) == (lang == "ko")
        out = start("clear")["hookSpecificOutput"]
        assert all(t in out["additionalContext"] for t in ("막힌 메시지 본문", "직전 요청", "직전 답변"))
        assert "도구 결과" not in out["additionalContext"]
        assert start("clear") is None          # 한 번만 넘겨준다

        assert send(f"{d}-b")["decision"] == "block"
        assert start("startup")                # /clear 대신 새 창을 열어도 이어받는다

        assert send(f"{d}-c")["decision"] == "block"
        assert send(f"{d}-c") is None          # 다시 보내면 통과
        assert start("clear") is None          # 이어 가기로 했으면 넘기지 않는다

        # wrap 스킬: 기록 폴더 이름으로 프로젝트를 찾으므로 가짜 설정 폴더에 기록을 둔다
        project = Path(d) / "config" / "projects" / "Proj"
        project.mkdir(parents=True)
        fake = fake.rename(project / "s1.jsonl")
        new = str(project / "new.jsonl")

        def save(note, session="s1"):
            return subprocess.run([sys.executable, str(HOOKS / "handoff_save.py"), session, str(Path(d) / "data")],
                                  input=note.encode("utf-8"), capture_output=True,
                                  env={**os.environ, "CLAUDE_CONFIG_DIR": str(Path(d) / "config"),
                                       "TOKEN_OPTIMIZER_LANG": lang}).returncode

        def context():
            return start("clear")["hookSpecificOutput"]["additionalContext"]

        assert save("") and save("가" * 3001) and save("메모", "없는세션")   # 저장하지 않고 실패로 끝난다
        assert start("clear") is None
        assert save("[다음 할 일] 메모 본문") == 0
        assert "메모 본문" in context()
        assert start("clear") is None

        assert save("가" * 3000) == 0          # 메모를 남긴 뒤 막혀도 둘 다 넘어가고 글자 제한을 지킨다
        assert send(f"{d}-d", "나" * 9000)["decision"] == "block"
        both = context()
        assert "가" * 3000 in both and "나" * 2500 in both and len(both) < 10_000

        assert save("메모 본문") == 0          # 막힌 메시지를 다시 보내도 메모는 남는다
        assert send(f"{d}-e")["decision"] == "block"
        assert send(f"{d}-e") is None
        assert "메모 본문" in context()

        for days, kept in ((6, True), (8, False)):   # 메모는 7일 동안 쓸 수 있다
            assert save("메모 본문") == 0
            state = Path(d) / "data" / ".handoff.json"
            saved = json.loads(state.read_text(encoding="utf-8"))
            saved["proj:wrap"]["saved_at"] = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
            state.write_text(json.dumps(saved), encoding="utf-8")
            assert bool(start("clear")) is kept
print("ok")
