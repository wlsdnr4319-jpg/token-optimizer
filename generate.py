import json
import os
import sys
from pathlib import Path

from diagnose import diagnose_all
from parse import CLAUDE_DIR

MIN_USD = 3.0   # 이보다 작은 패턴은 고칠 가치가 낮아 생략


def load_settings():
    f = CLAUDE_DIR / "settings.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}

def load_claude_md():
    f = CLAUDE_DIR / "CLAUDE.md"
    return f.read_text(encoding="utf-8") if f.exists() else ""

def extension_usage(settings, used):
    """설정된 MCP 서버·플러그인별 기록상 호출 수와 상태."""
    # shortcut: 사용자 범위 MCP 와 플러그인만 봄. 프로젝트 범위(.mcp.json)·claude.ai 커넥터는 로컬 설정에 목록이 없어 제외, 필요해지면 추가
    # shortcut: 메인 대화의 호출만 셈. subagent 안의 호출과 사용자가 직접 친 슬래시 명령은 0회로 잡힘
    cj = (CLAUDE_DIR if os.environ.get("CLAUDE_CONFIG_DIR") else Path.home()) / ".claude.json"
    conf = json.loads(cj.read_text(encoding="utf-8")) if cj.exists() else {}
    off = {s for p in conf.get("projects", {}).values() for s in p.get("disabledMcpServers", [])}
    rows = []
    for name in conf.get("mcpServers", {}):
        n = sum(c for k, c in used.items() if k.startswith(f"mcp__{name}__"))
        state = "사용 중" if n else ("꺼짐(일부 프로젝트)" if name in off else "끄기 후보")
        rows.append((f"MCP {name}", n, state, "/mcp 에서 Disable (VS Code·CLI 설정이 따로 저장됨)"))
    for key, on in settings.get("enabledPlugins", {}).items():
        p = key.split("@")[0]
        if p == "token-optimizer":
            continue   # 자기 자신은 hook 만 써서 호출 수가 늘 0
        n = sum(c for k, c in used.items() if k.startswith((f"Skill:{p}:", f"Agent:{p}:", f"mcp__plugin_{p}_")))
        state = "꺼짐" if not on else ("사용 중" if n else "끄기 후보")
        rows.append((f"플러그인 {p}", n, state, f'settings.json enabledPlugins "{key}": false'))
    return rows

# 패턴 이름 → (적용 여부 확인 함수 또는 None, 고치는 방법)
FIXES = {
    "캐시 만료 후 재시작": (
        lambda s: "stale_cache_guard" in json.dumps(s.get("hooks", {}))
        or any(on and k.startswith("token-optimizer@") for k, on in s.get("enabledPlugins", {}).items()),
        "token-optimizer 플러그인 설치 (1시간 넘게 쉰 큰 세션을 막고 /clear 뒤 이어받게 함)"),
    "맥락 1만+ 증가: Bash": (
        lambda s: s.get("bashOutputMaxChars", 30000) <= 10000,
        'settings.json 에 "bashOutputMaxChars": 10000 (기본 30000자, 넘는 출력은 파일로 빠지고 미리보기만 맥락에 남음)'),
    "맥락 1만+ 증가: Read": (
        lambda s: "큰 파일 읽기" in load_claude_md(),
        '~/.claude/CLAUDE.md 에 규칙 추가: "큰 파일 읽기: 상태 확인처럼 일부만 필요하면 Grep 으로 찾아 그 부분만 읽는다. 문서 전체를 근거로 만들거나 고치는 작업은 전체를 읽는다."'),
}


if __name__ == "__main__":
    settings = load_settings()
    sessions, found, _, used = diagnose_all(CLAUDE_DIR / "projects")
    if not used["응답"]:
        sys.exit(f"분석할 대화 기록이 없음: {CLAUDE_DIR / 'projects'}")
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
    print("\n설정된 확장 (호출 0회면 끄기 후보: 끄면 새 세션의 고정 맥락이 줄어듦. hook 이나 직접 친 슬래시 명령만 쓰는 플러그인은 0회로 보이니 확인 후 끄기)")
    for label, n, state, how in extension_usage(settings, used):
        print(f"- [{state}] {label}  {n}회" + (f"\n    → {how}" if state == "끄기 후보" else ""))