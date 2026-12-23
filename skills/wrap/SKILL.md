---
name: wrap
description: Save a short work note so a fresh session can continue after /clear (작업 매듭)
disable-model-invocation: true
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/hooks/handoff_save.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/hooks/handoff_save.py" *)
---

지금까지의 작업을 메모로 남겨, 맥락을 비운 새 세션이 바로 이어받게 한다. 사용자가 덧붙인 말: $ARGUMENTS

이미 대화에 있는 내용만으로 쓴다. 메모를 쓰려고 파일을 다시 읽거나 조사하지 않는다.

아래 명령 하나로 저장한다. `python3` 이 없으면 `python` 으로 바꾼다.

```
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/handoff_save.py" "${CLAUDE_SESSION_ID}" "${CLAUDE_PLUGIN_DATA}" <<'WRAP_NOTE'
[목표] 무엇을 왜 하는지
[결정] 정한 것과 이유, 해 봤지만 버린 방법과 이유
[상태] 끝난 것, 바꾼 파일 경로, 시험 결과(확인한 것과 못 한 것을 구분), 커밋 여부
[다음 할 일] 바로 시작할 수 있게 순서대로. 사용자 답을 기다리는 질문도 적는다
[주의] 사용자가 정한 규칙, 다시 겪기 쉬운 문제
WRAP_NOTE
```

- 사용자의 언어로, 3,000자 이하로 쓴다. 제목은 그 언어로 바꿔도 된다(영어: [Goal] [Decisions] [State] [Next] [Watch out]). 해당 없는 항목은 뺀다.
- 파일로 남아 있는 내용은 옮기지 말고 경로만 적는다. 새 세션이 읽을 수 없는 것(대화로만 정한 내용)을 우선한다.
- 비밀번호, 키, 개인정보는 적지 않는다. git 명령은 그대로 쓰지 말고 말로 적는다("커밋 남음").

저장되면 메모의 [다음 할 일]만 짧게 보여 주고, `/clear` 를 입력한 뒤 "계속"이라고 보내면 이어진다고 알린다. 저장에 실패하면 `/clear` 를 권하지 말고 오류를 알린다.
