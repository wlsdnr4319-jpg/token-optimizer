import json
from pathlib import Path

from diagnose import diagnose_all

CLAUDE_DIR = Path.home() / ".claude"
MIN_USD = 3.0   # 이보다 작은 패턴은 고칠 가치가 낮아 생략


def load_settings():
    f = CLAUDE_DIR / "settings.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}

def load_claude_md():
    f = CLAUDE_DIR / "CLAUDE.md"
    return f.read_text(encoding="utf-8") if f.exists() else ""


# 패턴 이름 → (적용 여부 확인 함수 또는 None, 고치는 방법)
FIXES = {
    "캐시 만료 후 재시작": (
        lambda s: "stale_cache_guard" in json.dumps(s.get("hooks", {})),
        "UserPromptSubmit hook 으로 hooks/stale_cache_guard.py 등록"),
    "맥락 1만+ 증가: Bash": (
        lambda s: s.get("bashOutputMaxChars", 30000) <= 10000,
        'settings.json 에 "bashOutputMaxChars": 10000 (기본 30000자, 넘는 출력은 파일로 빠지고 미리보기만 맥락에 남음)'),
    "맥락 1만+ 증가: Read": (
        lambda s: "큰 파일 읽기" in load_claude_md(),
        "CLAUDE.md 규칙: 상태 확인처럼 일부만 필요하면 Grep 으로 찾아 그 부분만 읽고, 문서 전체를 근거로 만들거나 고치는 작업은 전체를 읽기"),
}


if __name__ == "__main__":
    settings = load_settings()
    sessions, found, _ = diagnose_all(CLAUDE_DIR / "projects")
    print(f"세션 {len(sessions)}개 기준 추천 (${MIN_USD:.0f} 이상 패턴만)\n")
    for name, items in sorted(found.items(), key=lambda x: -sum(c for _, c in x[1])):
        usd = sum(c for _, c in items)
        if usd < MIN_USD:
            continue
        if name not in FIXES:
            print(f"- [방법 없음] {name}  ${usd:.2f}")
            continue
        check, how = FIXES[name]
        state = "확인 필요" if check is None else ("적용됨" if check(settings) else "미적용")
        print(f"- [{state}] {name}  ${usd:.2f}\n    → {how}")
