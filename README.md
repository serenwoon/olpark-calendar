# 올림픽공원 붐비는 날 달력

공연을 보러 가지 않는 사람(스포츠센터 회원 · 주민 · 산책객)에게, 올림픽공원 주차장이 공연 때문에 평소보다 붐비는 날과 시간을 달력과 캘린더 구독으로 알려 준다.

- 페이지: https://serenwoon.github.io/olpark-calendar/
- 캘린더 구독: https://serenwoon.github.io/olpark-calendar/olpark.ics

## 쓰는 데이터

- 한국체육산업개발(주) 「올림픽공원 2025 차량입출차, 공연, 날씨정보 등 연계 데이터」 — 문화공공데이터광장 오픈API. 2025년 시간대별 주차 대수 · 공연 · 날씨 7,803건
- 한국체육산업개발(주) 「올림픽공원 공연정보」 — 올림픽공원 홈페이지 일정안내

## 도는 방식

1. `scripts/fetch_linked.py` — 연계 데이터를 받는다(`.env`의 `KCISA_KEY`). 한 번만 하면 된다.
2. `scripts/build.py` — 2025 기록에서 날 유형 다섯 가지의 시간대 곡선을 뽑아 `data/profiles.json`에 두고, 앞으로 13주의 공연 일정에 입혀 `docs/`의 페이지 · `olpark.ics` · `calendar.json`을 만든다.
3. GitHub Actions가 매일 06:10에 2번을 다시 돌린다. 서버와 키가 필요 없다.

판정 규칙과 한계는 페이지 아래쪽에 적혀 있다.
