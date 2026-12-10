# 장표 시안 (문서형, 1장·7장)

상태: 동희님 선택 대기(2026-12-10). 방향은 밝은 문서형으로 정해졌고(14:11), 아래 세 안은 그 안에서의 변형임. 내용은 [장면 초안](../scene-draft.md) SCENE-001·SCENE-007 기준.

| 안 | 1장 문제의식 | 7장 시연 | 특징 |
| --- | --- | --- | --- |
| 1. 양식지 | [PNG](v1-form/slide01.png) · [HTML](v1-form/slide01.html) | [PNG](v1-form/slide07.png) · [HTML](v1-form/slide07.html) | 크림색 종이, 인수인계서 양식 같은 표. 강조색은 주홍 하나. 1장은 '떠나기 전 · 떠나는 날 · 떠난 뒤' × '받은 것 · 막히는 곳 · 남는 것' 표 |
| 2. 편집 지면 | [PNG](v2-editorial/slide01.png) · [HTML](v2-editorial/slide01.html) | [PNG](v2-editorial/slide07.png) · [HTML](v2-editorial/slide07.html) | 흰 바탕, 명조 제목, 가는 선. 1장은 가로 시간 축 하나, 7장 왼쪽은 세로 선 위 점이 켜짐. 강조색 파랑 |
| 3. 카드 | [PNG](v3-card/slide01.png) · [HTML](v3-card/slide01.html) | [PNG](v3-card/slide07.png) · [HTML](v3-card/slide07.html) | 연회색 바탕에 흰 카드, 둥근 모서리. 7장 왼쪽은 단계 카드가 채워짐. 강조색 청록 |

- 7장 오른쪽은 실제 서비스 녹화가 들어갈 자리라 시안에서는 화면 골격만 그림(16:9). 아래 줄은 자막.
- 1장의 '정산 마감 25일 / 말일'은 장면 예시이며 시연 건의 실제 항목으로 바꿈(발표자 노트에 적음). 규모(통계) 단계는 원 출처 확인 전이라 뺌.
- 다시 만들기: 이 폴더에서 `python3 -I build.py`. PNG는 Chromium 헤드리스 1920×1080.

## 점검(2026-12-10)

- `corthex-uxui` page-check.js(줄바꿈 keep-all, 넘침, 대비, 접근성 기본): 여섯 파일 모두 error 0, warn 0(1920 폭만 측정).
- PNG 여섯 장을 눈으로 확인: 단어 중간 끊김·넘침 없음.
- 측정 안 함: 1920 외 폭(장표는 1920×1080 고정 무대), 프로젝터·압축 영상에서의 대비, 모션(시안은 정지 화면).
