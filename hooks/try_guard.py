# 하루 전 응답이 있는 가짜 기록으로 hook 을 두 번 실행해 본다
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOOK = Path(__file__).with_name("stale_cache_guard.py")
fake = Path(tempfile.gettempdir()) / "fake_transcript.jsonl"
line = {"type": "assistant", "timestamp": "2026-12-21T03:00:00.000Z",
        "message": {"model": "claude-opus-5-5",
                    "usage": {"input_tokens": 2, "cache_creation_input_tokens": 600,
                              "cache_read_input_tokens": 190000}}}
fake.write_text(json.dumps(line) + "\n", encoding="utf-8")

hook_input = json.dumps({"session_id": f"try-{time.time()}", "transcript_path": str(fake), "prompt": "안녕"})
for i in (1, 2):
    out = subprocess.run([sys.executable, str(HOOK)], input=hook_input.encode("utf-8"), capture_output=True)
    result = out.stdout.decode("utf-8").strip()
    print(f"{i}번째 전송:", json.loads(result)["reason"] if result else "(통과)")