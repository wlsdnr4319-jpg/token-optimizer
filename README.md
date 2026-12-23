# token-optimizer

Claude Code 대화 기록에서 토큰이 새는 곳을 찾고, 가장 큰 낭비를 줄여 주는 플러그인입니다.

> English: A Claude Code plugin that finds token waste in your local transcripts, and hands your work over to a fresh context after a long break. Messages and reports are currently in Korean only.

## 왜 필요한가

Claude Code는 매번 대화 전체(맥락)를 다시 보내고, 이를 캐시에 저장해 비용을 줄입니다. 1시간 캐시가 만료된 뒤 큰 세션에 메시지를 보내면 맥락 전체를 다시 저장해야 합니다. 이 플러그인은 그 순간에 알려 주고, 맥락을 비운 뒤에도 하던 일을 잇게 해 줍니다.

## 설치

Python 3.8 이상이 필요합니다. 추가 패키지는 없습니다. 윈도우는 [Git for Windows](https://git-scm.com/downloads/win)도 필요합니다.

Claude Code에서 입력합니다.

```
/plugin marketplace add wlsdnr4319-jpg/token-optimizer
/plugin install token-optimizer@token-optimizer
```

설치한 뒤 Claude Code를 다시 시작합니다.

## 기능

### 1. 오래 쉰 세션 이어받기 (자동)

마지막 응답 후 1시간이 지났고 맥락이 5만 토큰 이상이면, 첫 메시지를 한 번 막고 예상 비용을 보여 줍니다.

- `/clear` 입력 후 "계속": 맥락을 비우고 막힌 메시지, 직전 요청, 직전 답변만 넘겨받아 이어 갑니다.
- 같은 메시지를 다시 보내기: 맥락을 그대로 두고 이어 갑니다.

### 2. 낭비 진단

```
/token-optimizer:report
```

캐시 만료 재시작, 맥락을 크게 늘린 도구, 같은 파일 다시 읽기, 쓰지 않는 MCP 서버와 플러그인을 찾아 고치는 방법을 알려 줍니다. 설정을 자동으로 바꾸지 않습니다.

### 3. 적용 전후 비교

저장소를 내려받아 기준 시각을 넣으면 응답 1,000개당 횟수와 비용을 비교합니다.

```
python compare.py 2026-12-22T14:00
```

## 개인정보

- 모든 분석은 내 컴퓨터에서만 하고, 스크립트는 네트워크에 접속하지 않습니다. `/token-optimizer:report`의 결과 글은 Claude가 읽고 정리합니다.
- 이어받기용으로 막힌 메시지와 직전 대화 일부를 플러그인 데이터 폴더(`~/.claude/plugins/data/`)에 저장합니다. 새 세션에 넘기면 지웁니다.
- 대화 기록 원본은 고치거나 지우지 않습니다.

## 한계

- 금액은 API 가격으로 환산한 추정치입니다. 정액 구독의 실제 청구액이 아닙니다.
- 가격표(`pricing.py`)는 직접 관리합니다. 없는 모델은 비용에서 빠지고 경고가 나옵니다.
- 이어받기는 직전 대화 한 번만 넘깁니다. 긴 글은 잘리고 이미지는 넘어가지 않습니다. 오래된 결정은 문서로 남겨 두세요.
- 1시간 캐시를 기준으로 합니다. 5분 캐시를 쓰는 환경에서는 더 일찍 만료됩니다.

## 시험

```
python hooks/try_guard.py
```

## 라이선스

MIT
