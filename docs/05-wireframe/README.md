# 05 와이어프레임

> 초안 · 체크포인트 대기

입력: [사용자 흐름](../03-user-flow/flows.md), [사이트맵](sitemap.yaml). 7 화면, 7 경로, 42 상태. API 연결은 07에서 확정.

| 화면 | 경로 | 역할 | 흐름 |
| --- | --- | --- | --- |
| [SCR-01 자료 수집](SCR-01.md) | / | A | FL-01, FL-02 |
| [SCR-02 인수인계 작성](SCR-02.md) | /draft | A | FL-01, FL-02 |
| [SCR-03 검토](SCR-03.md) | /review | C | FL-01, FL-03 |
| [SCR-04 문의함](SCR-04.md) | /inquiries | C | FL-01, FL-05 |
| [SCR-05 승인본](SCR-05.md) | /handover | B | FL-01, FL-04, FL-05 |
| [SCR-06 베타봇](SCR-06.md) | /chat | B | FL-01, FL-04, FL-05 |
| [SCR-07 버전 관리](SCR-07.md) | /versions | C | FL-01, FL-03, FL-05 |
