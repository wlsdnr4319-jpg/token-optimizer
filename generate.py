import json
import os
import sys
from pathlib import Path

from context import recommend_window
from diagnose import diagnose_all
from lang import tr
from parse import CLAUDE_DIR

MIN_USD = 3.0   # 이보다 작은 패턴은 고칠 가치가 낮아 생략


IN_USE, OFF = tr("사용 중", "in use"), tr("꺼짐", "off")
CANDIDATE = tr("끄기 후보", "consider disabling")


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
        state = IN_USE if n else (tr("꺼짐(일부 프로젝트)", "off in some projects") if name in off else CANDIDATE)
        rows.append((f"MCP {name}", n, state, tr("/mcp 에서 Disable (VS Code·CLI 설정이 따로 저장됨)",
                                                    "Disable it in /mcp (VS Code and CLI keep separate settings)")))
    for key, on in settings.get("enabledPlugins", {}).items():
        p = key.split("@")[0]
        if p == "token-optimizer":
            continue   # 자기 자신은 hook 만 써서 호출 수가 늘 0
        n = sum(c for k, c in used.items() if k.startswith((f"Skill:{p}:", f"Agent:{p}:", f"mcp__plugin_{p}_")))
        state = OFF if not on else (IN_USE if n else CANDIDATE)
        rows.append((tr("플러그인", "plugin") + f" {p}", n, state, f'settings.json enabledPlugins "{key}": false'))
    return rows

def compact_windows(settings):
    """설정된 autoCompactWindow 값들. 모델별 값이 전체 값보다 우선이라 둘 다 본다."""
    per_model = [m.get("autoCompactWindow") for m in settings.get("modelSettings", {}).values()]
    return [settings.get("autoCompactWindow")] + [w for w in per_model if w is not None]


# 패턴 이름 → (적용 여부 확인 함수, 고치는 방법)
FIXES = {
    tr("캐시 만료 후 재시작", "Restart after cache expiry"): (
        lambda s: "stale_cache_guard" in json.dumps(s.get("hooks", {}))
        or any(on and k.startswith("token-optimizer@") for k, on in s.get("enabledPlugins", {}).items()),
        tr("token-optimizer 플러그인 설치 (1시간 넘게 쉰 큰 세션을 막고 /clear 뒤 이어받게 함)",
           "Install the token-optimizer plugin (stops large sessions idle for 1h+ and hands work over after /clear)")),
    tr("맥락 1만+ 증가: Bash", "Context +10k: Bash"): (
        lambda s: s.get("bashOutputMaxChars", 30000) <= 10000,
        tr('settings.json 에 "bashOutputMaxChars": 10000 (기본 30000자, 넘는 출력은 파일로 빠지고 미리보기만 맥락에 남음)',
           'Set "bashOutputMaxChars": 10000 in settings.json (default 30000; longer output goes to a file with a preview)')),
    tr("맥락 1만+ 증가: Read", "Context +10k: Read"): (
        lambda s: any(t in load_claude_md() for t in ("큰 파일 읽기", "Reading large files")),
        tr('~/.claude/CLAUDE.md 에 규칙 추가: "큰 파일 읽기: 상태 확인처럼 일부만 필요하면 Grep 으로 찾아 그 부분만 읽는다. 문서 전체를 근거로 만들거나 고치는 작업은 전체를 읽는다."',
           'Add a rule to ~/.claude/CLAUDE.md: "Reading large files: when only a part is needed, find it with Grep and read that part. Read the whole file when the work depends on all of it."')),
}


if __name__ == "__main__":
    settings = load_settings()
    sessions, found, _, used, timelines = diagnose_all(CLAUDE_DIR / "projects")
    if not used["응답"]:
        sys.exit(tr("분석할 대화 기록이 없음", "No transcripts to analyze") + f": {CLAUDE_DIR / 'projects'}")
    print(tr(f"세션 {len(sessions)}개 기준 추천 (${MIN_USD:.0f} 이상 패턴만)\n",
             f"Recommendations from {len(sessions)} sessions (patterns of ${MIN_USD:.0f} or more)\n"))
    for name, items in sorted(found.items(), key=lambda x: -sum(c for _, c in x[1])):
        usd = sum(c for _, c in items)
        if usd < MIN_USD:
            continue
        if name not in FIXES:
            print(f"- [{tr('방법 없음', 'no known fix')}] {name}  ${usd:.2f}")
            continue
        check, how = FIXES[name]
        state = tr("적용됨", "applied") if check(settings) else tr("미적용", "not applied")
        print(f"- [{state}] {name}  ${usd:.2f}\n    → {how}")
    window, usd = recommend_window(timelines)
    if window and usd >= MIN_USD:
        done = all(isinstance(w, int) and w <= window for w in compact_windows(settings))
        state = tr("적용됨", "applied") if done else tr("미적용", "not applied")
        print(tr(f"- [{state}] 큰 맥락을 오래 끌고 감: 일찍 압축했다면 약 ${usd:.2f} 절약 (다른 항목과 겹침)\n"
                 f'    → settings.json 에 "autoCompactWindow": {window} (modelSettings 에 모델별 값이 있으면 그것도). '
                 "압축하면 세부 내용이 일부 사라지니 중요한 결정은 문서로 남기기",
                 f"- [{state}] Large context carried for long: compacting earlier would have saved about ${usd:.2f} (overlaps other items)\n"
                 f'    → Set "autoCompactWindow": {window} in settings.json (and any per-model value in modelSettings). '
                 "Compaction drops some detail, so keep important decisions in a document"))

    print(tr("\n설정된 확장 (호출 0회면 끄기 후보: 끄면 새 세션의 고정 맥락이 줄어듦. hook 이나 직접 친 슬래시 명령만 쓰는 플러그인은 0회로 보이니 확인 후 끄기)",
             "\nConfigured extensions (0 calls: consider disabling to shrink every new session's fixed context. "
             "Plugins used only through hooks or typed slash commands also show 0, so check first)"))
    for label, n, state, how in extension_usage(settings, used):
        print(f"- [{state}] {label}  " + tr(f"{n}회", f"{n} calls") + (f"\n    → {how}" if state == CANDIDATE else ""))