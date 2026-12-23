---
name: report
description: Diagnose token waste in my Claude Code transcripts and suggest fixes (토큰 낭비 진단)
disable-model-invocation: true
---

아래 두 명령을 실행한다. `python3` 이 없으면 `python` 으로 바꾼다. 둘 다 읽기만 한다.

```
python3 "${CLAUDE_PLUGIN_ROOT}/diagnose.py"
python3 "${CLAUDE_PLUGIN_ROOT}/generate.py"
```

결과를 사용자의 언어로 짧게 정리한다.

1. 총비용, 그중 맥락 10만 토큰을 넘은 요청의 비중, 비용이 큰 낭비 패턴 3개까지와 추정 비용. 금액은 API 가격 환산이며 정액 구독자의 실제 청구액이 아니라고 밝힌다.
2. [미적용]/[not applied], [끄기 후보]/[consider disabling] 항목과 고치는 방법.
3. `※ 가격 없음`/`※ No price` 경고가 있으면 그 모델의 비용이 빠졌다고 알린다.

설정 파일은 사용자가 요청하기 전에는 고치지 않는다.
