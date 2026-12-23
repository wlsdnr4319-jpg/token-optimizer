"""wrap 스킬이 부른다: 표준 입력으로 받은 작업 메모를 저장해 /clear 뒤 새 세션에 넘긴다.

사용법: handoff_save.py <세션 ID> [데이터 폴더]
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

if len(sys.argv) > 2:   # Bash 도구에는 CLAUDE_PLUGIN_DATA 가 없어 스킬이 경로를 넘겨준다
    os.environ["CLAUDE_PLUGIN_DATA"] = sys.argv[2]

from stale_cache_guard import DATA, HANDOFF, project_key, read_state, tr, wrap_key  # noqa: E402

CLAUDE_DIR = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
MAX_CHARS = 3000   # hook 이 넣는 글은 10,000자 제한. 막힌 메시지와 함께 들어가도 넘지 않게


def main():
    note = sys.stdin.buffer.read().decode("utf-8").strip()
    if not note:
        sys.exit(tr("메모가 비어 있어 저장하지 않았습니다.", "The note is empty. Nothing was saved."))
    if len(note) > MAX_CHARS:   # 잘라 저장하면 끝에 있는 다음 할 일이 사라진다
        sys.exit(tr(f"메모가 {len(note):,}자입니다. {MAX_CHARS:,}자 이하로 줄여 다시 저장하세요.",
                    f"The note is {len(note):,} characters. Shorten it to {MAX_CHARS:,} or fewer and save again."))
    transcript = next((CLAUDE_DIR / "projects").glob(f"*/{sys.argv[1]}.jsonl"), None)
    if transcript is None:
        sys.exit(tr("이 세션의 기록 파일을 찾지 못해 저장하지 않았습니다.",
                    "Could not find this session's transcript. Nothing was saved."))

    handoff = read_state(HANDOFF)
    handoff[wrap_key(project_key(transcript))] = {"saved_at": datetime.now(timezone.utc).isoformat(), "note": note}
    DATA.mkdir(parents=True, exist_ok=True)
    HANDOFF.write_text(json.dumps(handoff), encoding="utf-8")
    print(tr(f"저장했습니다 ({len(note):,}자).", f"Saved ({len(note):,} characters)."))


if __name__ == "__main__":
    if hasattr(sys.stderr, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # 윈도우 기본 cp949 면 한글이 깨짐
        sys.stderr.reconfigure(encoding="utf-8")
    main()
