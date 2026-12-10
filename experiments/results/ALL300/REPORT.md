# 1,062개 원본 문서 검색 실험 — 300문항 집계
집계 시각: 2026-12-10T17:19:16+09:00. 기본 비교 test 200, 보조 dev 100 및 합계 300. 설정: [FREEZE.md](FREEZE.md).
검색 지표는 근거가 있는 문항만, 답 정확도는 채점 결과가 기록된 실제 문항 전체를 분모로 사용합니다. 오류는 성공으로 치지 않습니다. 괄호: 비율 및 Wilson 95% 신뢰구간(%). 미완은 실제 측정 n/목표 n입니다.
비교 기준: 검색 A/R0-lite, 정확도 G2. Δ와 p는 같은 분할·같은 문항 ID의 정답 여부만 비교한 paired exact 양측 McNemar (다중비교 보정 없음); 비교 n은 paired n. Kiwi 대조군 및 Agent R0 비교는 별도 표.
A/top50 및 R5 raw Agent top25는 후보 풀/원시 답으로, top5 검색과 직접 우열 비교하지 않습니다. G1 검색 test 지연은 질의 임베딩 배치 후 cosine 순위 계산 시간; dev는 기존 배치 임베딩 지연 포함 여부가 달라 직접 시간 비교하지 않습니다.
지연: 검색/Agent 원시 기록과 답변 경로를 분리합니다. R3 답변 경로는 기록된 R0 지연+R3 추가 실측의 합(동일 경로 전체 재실행 아님). R5 dev의 답변 경로는 최종 채점 포함 전체 처리 시간이며 test의 answer_ms는 생성 완료까지로, 두 지연은 직접 비교하지 않습니다.
완료된 test 200문항 칸 중 최고: R0-K Agent 142/200 (71.0%; 64.4–76.8). R3 대비 +2.0pp; p=0.503; n=200. 2단계 선택은 16:00 기준 승인대로 R3 한 번만 유지합니다.

## test 결과
| 칸 | 검색 n | 답 n | hit_all | hit_any | 정확도 | partial | 검색/채점 오류 | Δ hit_all·p | Δ hit_any·p | Δ 정확도·p | 검색/Agent 중앙값(ms) | 답변 경로 중앙값(ms) |
|---|---:|---:|---|---|---|---:|---:|---|---|---|---:|---:|
| A / R0-lite | 200/200 | — | 72/170 (42.4%; 35.2–49.9) | 112/170 (65.9%; 58.5–72.6) | — | — | 0/— | — | — | — | 1862 | — |
| A / top50 | 200/200 | — | 118/170 (69.4%; 62.1–75.8) | 155/170 (91.2%; 86.0–94.6) | — | — | 0/— | +27.1pp; p=2.84e-14; n=170 | +25.3pp; p=2.27e-13; n=170 | — | 1923 | — |
| G1 | 200/200 | 200/200 | 14/170 (8.2%; 5.0–13.3) | 30/170 (17.6%; 12.7–24.1) | 84/200 (42.0%; 35.4–48.9) | 21 | 0/0 | -34.1pp; p=1.06e-16; n=170 | -48.2pp; p=4.32e-21; n=170 | -11.5pp; p=0.000191; n=200 | 31 | 2544 |
| G2 | 200/200 | 200/200 | 54/170 (31.8%; 25.2–39.1) | 104/170 (61.2%; 53.7–68.2) | 107/200 (53.5%; 46.6–60.3) | 25 | 0/0 | -10.6pp; p=0.0021; n=170 | -4.7pp; p=0.256; n=170 | — | 2 | 2891 |
| G2-K | 200/200 | 200/200 | 44/170 (25.9%; 19.9–32.9) | 67/170 (39.4%; 32.4–46.9) | 99/200 (49.5%; 42.6–56.4) | 5 | 0/0 | -16.5pp; p=5.77e-08; n=170 | -26.5pp; p=3.74e-08; n=170 | -4.0pp; p=0.291; n=200 | 4 | 2146 |
| R0 Agent | 200/200 | 200/200 | 79/170 (46.5%; 39.1–54.0) | 139/170 (81.8%; 75.3–86.8) | 126/200 (63.0%; 56.1–69.4) | 45 | 2/2 | +4.1pp; p=0.0923; n=170 | +15.9pp; p=4.63e-07; n=170 | +9.5pp; p=0.00338; n=200 | 45895 | 45895 |
| R1 retrieval | 200/200 | — | 76/170 (44.7%; 37.4–52.2) | 147/170 (86.5%; 80.5–90.8) | — | — | 0/— | +2.4pp; p=0.454; n=170 | +20.6pp; p=2.84e-09; n=170 | — | 3846 | — |
| R1 Agent | 200/200 | 200/200 | 66/170 (38.8%; 31.8–46.3) | 126/170 (74.1%; 67.1–80.1) | 119/200 (59.5%; 52.6–66.1) | 52 | 1/1 | -3.5pp; p=0.362; n=170 | +8.2pp; p=0.0759; n=170 | +6.0pp; p=0.0884; n=200 | 33592 | 33592 |
| R2 reference | 200/200 | — | 97/170 (57.1%; 49.5–64.3) | 153/170 (90.0%; 84.6–93.7) | — | — | 0/— | +14.7pp; p=4.17e-07; n=170 | +24.1pp; p=9.09e-13; n=170 | — | 1075 | — |
| R2-in Agent | 200/200 | 200/200 | 78/170 (45.9%; 38.6–53.4) | 144/170 (84.7%; 78.5–89.3) | 126/200 (63.0%; 56.1–69.4) | 43 | 1/1 | +3.5pp; p=0.263; n=170 | +18.8pp; p=1.94e-08; n=170 | +9.5pp; p=0.000546; n=200 | 35470 | 35470 |
| R3 RRF + GEN | 200/200 | 200/200 | 91/170 (53.5%; 46.0–60.9) | 148/170 (87.1%; 81.2–91.3) | 138/200 (69.0%; 62.3–75.0) | 44 | 0/0 | +11.2pp; p=2.1e-05; n=170 | +21.2pp; p=2.84e-10; n=170 | +15.5pp; p=3.35e-07; n=200 | 16 | 49760 |
| R3-tool Agent (S30 연결 검증) | 해당 없음 | — | — | — | — | — | 0/— | — | — | — | — | — |
| R4 Agent | 200/200 | 200/200 | 75/170 (44.1%; 36.9–51.6) | 143/170 (84.1%; 77.9–88.8) | 132/200 (66.0%; 59.2–72.2) | 45 | 0/0 | +1.8pp; p=0.664; n=170 | +18.2pp; p=3.12e-06; n=170 | +12.5pp; p=0.000112; n=200 | 34594 | 34594 |
| R4-X retrieval | 200/200 | — | 71/170 (41.8%; 34.6–49.3) | 131/170 (77.1%; 70.2–82.7) | — | — | 0/— | -0.6pp; p=1; n=170 | +11.2pp; p=0.0163; n=170 | — | 217 | — |
| R4-K retrieval | 200/200 | — | 52/170 (30.6%; 24.2–37.9) | 109/170 (64.1%; 56.7–70.9) | — | — | 0/— | -11.8pp; p=0.000325; n=170 | -1.8pp; p=0.798; n=170 | — | 214 | — |
| R4-X Agent | 200/200 | 200/200 | 77/170 (45.3%; 38.0–52.8) | 143/170 (84.1%; 77.9–88.8) | 135/200 (67.5%; 60.7–73.6) | 40 | 0/0 | +2.9pp; p=0.424; n=170 | +18.2pp; p=1.47e-05; n=170 | +14.0pp; p=2.46e-07; n=200 | 29670 | 29670 |
| R4-K Agent | 200/200 | 200/200 | 76/170 (44.7%; 37.4–52.2) | 137/170 (80.6%; 74.0–85.8) | 125/200 (62.5%; 55.6–68.9) | 50 | 0/0 | +2.4pp; p=0.572; n=170 | +14.7pp; p=0.000346; n=170 | +9.0pp; p=0.00792; n=200 | 43720 | 43720 |
| R5 RRF + GEN | 200/200 | 200/200 | 88/170 (51.8%; 44.3–59.2) | 145/170 (85.3%; 79.2–89.8) | 136/200 (68.0%; 61.2–74.1) | 45 | 3/3 | +9.4pp; p=0.00154; n=170 | +19.4pp; p=3.61e-08; n=170 | +14.5pp; p=4.87e-06; n=200 | 48485 | 52353 |
| R5 raw Agent top25 | 200/200 | 200/200 | 78/170 (45.9%; 38.6–53.4) | 141/170 (82.9%; 76.6–87.9) | 126/200 (63.0%; 56.1–69.4) | 39 | 3/3 | +3.5pp; p=0.286; n=170 | +17.1pp; p=2.43e-06; n=170 | +9.5pp; p=0.0054; n=200 | 48484 | 48484 |
| R0-X retrieval | 200/200 | — | 83/170 (48.8%; 41.4–56.3) | 150/170 (88.2%; 82.5–92.3) | — | — | 0/— | +6.5pp; p=0.0266; n=170 | +22.4pp; p=7.28e-12; n=170 | — | 1838 | — |
| R0-K retrieval | 200/200 | — | 63/170 (37.1%; 30.2–44.5) | 134/170 (78.8%; 72.1–84.3) | — | — | 0/— | -5.3pp; p=0.122; n=170 | +12.9pp; p=0.00209; n=170 | — | 1837 | — |
| R0-X Agent | 200/200 | 200/200 | 78/170 (45.9%; 38.6–53.4) | 140/170 (82.4%; 75.9–87.3) | 133/200 (66.5%; 59.7–72.7) | 43 | 0/0 | +3.5pp; p=0.18; n=170 | +16.5pp; p=7.66e-07; n=170 | +13.0pp; p=1.29e-05; n=200 | 22574 | 22574 |
| R0-K Agent | 200/200 | 200/200 | 82/170 (48.2%; 40.8–55.7) | 144/170 (84.7%; 78.5–89.3) | 142/200 (71.0%; 64.4–76.8) | 33 | 0/0 | +5.9pp; p=0.0525; n=170 | +18.8pp; p=4.43e-07; n=170 | +17.5pp; p=7.88e-08; n=200 | 29366 | 29366 |

## dev 결과
| 칸 | 검색 n | 답 n | hit_all | hit_any | 정확도 | partial | 검색/채점 오류 | Δ hit_all·p | Δ hit_any·p | Δ 정확도·p | 검색/Agent 중앙값(ms) | 답변 경로 중앙값(ms) |
|---|---:|---:|---|---|---|---:|---:|---|---|---|---:|---:|
| A / R0-lite | 100/100 | — | 34/85 (40.0%; 30.2–50.6) | 57/85 (67.1%; 56.5–76.1) | — | — | 0/— | — | — | — | 1388 | — |
| A / top50 | 100/100 | — | 56/85 (65.9%; 55.3–75.1) | 80/85 (94.1%; 87.0–97.5) | — | — | 0/— | +25.9pp; p=4.77e-07; n=85 | +27.1pp; p=2.38e-07; n=85 | — | 1471 | — |
| G1 | 100/100 | 100/100 | 4/85 (4.7%; 1.8–11.5) | 16/85 (18.8%; 11.9–28.4) | 46/100 (46.0%; 36.6–55.7) | 11 | 0/0 | -35.3pp; p=1.86e-09; n=85 | -48.2pp; p=9.09e-13; n=85 | -20.0pp; p=3.59e-05; n=100 | 860 | 2643 |
| G2 | 100/100 | 100/100 | 30/85 (35.3%; 26.0–45.9) | 50/85 (58.8%; 48.2–68.7) | 66/100 (66.0%; 56.3–74.5) | 25 | 0/0 | -4.7pp; p=0.454; n=85 | -8.2pp; p=0.189; n=85 | — | 3 | 2323 |
| G2-K | 100/100 | 100/100 | 18/85 (21.2%; 13.8–31.0) | 39/85 (45.9%; 35.7–56.4) | 58/100 (58.0%; 48.2–67.2) | 11 | 0/0 | -18.8pp; p=0.000145; n=85 | -21.2pp; p=0.000912; n=85 | -8.0pp; p=0.0963; n=100 | 3 | 2421 |
| R0 Agent | 100/100 | 100/100 | 40/85 (47.1%; 36.8–57.6) | 67/85 (78.8%; 69.0–86.2) | 57/100 (57.0%; 47.2–66.3) | 28 | 3/3 | +7.1pp; p=0.109; n=85 | +11.8pp; p=0.00195; n=85 | -9.0pp; p=0.136; n=100 | 27473 | 27473 |
| R1 retrieval | 100/100 | — | 39/85 (45.9%; 35.7–56.4) | 67/85 (78.8%; 69.0–86.2) | — | — | 0/— | +5.9pp; p=0.227; n=85 | +11.8pp; p=0.0213; n=85 | — | 2578 | — |
| R1 Agent | 100/100 | 100/100 | 27/85 (31.8%; 22.8–42.3) | 55/85 (64.7%; 54.1–74.0) | 48/100 (48.0%; 38.5–57.7) | 30 | 4/4 | -8.2pp; p=0.118; n=85 | -2.4pp; p=0.839; n=85 | -18.0pp; p=0.0021; n=100 | 26707 | 26707 |
| R2 reference | 100/100 | — | 48/85 (56.5%; 45.9–66.5) | 75/85 (88.2%; 79.7–93.5) | — | — | 0/— | +16.5pp; p=0.000519; n=85 | +21.2pp; p=0.000277; n=85 | — | 957 | — |
| R2-in Agent | 100/100 | 100/100 | 43/85 (50.6%; 40.2–61.0) | 71/85 (83.5%; 74.2–89.9) | 56/100 (56.0%; 46.2–65.3) | 33 | 2/2 | +10.6pp; p=0.0117; n=85 | +16.5pp; p=0.000519; n=85 | -10.0pp; p=0.0414; n=100 | 30700 | 30700 |
| R3 RRF + GEN | 100/100 | 100/100 | 42/85 (49.4%; 39.0–59.8) | 76/85 (89.4%; 81.1–94.3) | 69/100 (69.0%; 59.4–77.2) | 23 | 0/0 | +9.4pp; p=0.0386; n=85 | +22.4pp; p=3.81e-06; n=85 | +3.0pp; p=0.629; n=100 | 8 | 31353 |
| R3-tool Agent (S30 연결 검증) | 30/30 | 30/30 | 13/26 (50.0%; 32.1–67.9) | 21/26 (80.8%; 62.1–91.5) | 19/30 (63.3%; 45.5–78.1) | 8 | 1/1 | +7.7pp; p=0.5; n=26 | +7.7pp; p=0.5; n=26 | -3.3pp; p=1; n=30 | 22592 | 22592 |
| R4 Agent | 100/100 | 100/100 | 41/85 (48.2%; 37.9–58.7) | 70/85 (82.4%; 72.9–89.0) | 60/100 (60.0%; 50.2–69.1) | 28 | 1/1 | +8.2pp; p=0.118; n=85 | +15.3pp; p=0.0106; n=85 | -6.0pp; p=0.263; n=100 | 23483 | 23483 |
| R4-X retrieval | 100/100 | — | 40/85 (47.1%; 36.8–57.6) | 69/85 (81.2%; 71.6–88.1) | — | — | 0/— | +7.1pp; p=0.18; n=85 | +14.1pp; p=0.029; n=85 | — | 207 | — |
| R4-K retrieval | 100/100 | — | 44/85 (51.8%; 41.3–62.1) | 62/85 (72.9%; 62.7–81.2) | — | — | 0/— | +11.8pp; p=0.0309; n=85 | +5.9pp; p=0.332; n=85 | — | 205 | — |
| R4-X Agent | 100/100 | 100/100 | 43/85 (50.6%; 40.2–61.0) | 73/85 (85.9%; 76.9–91.7) | 66/100 (66.0%; 56.3–74.5) | 23 | 0/0 | +10.6pp; p=0.0352; n=85 | +18.8pp; p=0.00154; n=85 | +0.0pp; p=1; n=100 | 23350 | 23350 |
| R4-K Agent | 100/100 | 100/100 | 41/85 (48.2%; 37.9–58.7) | 64/85 (75.3%; 65.2–83.2) | 60/100 (60.0%; 50.2–69.1) | 32 | 0/0 | +8.2pp; p=0.0923; n=85 | +8.2pp; p=0.189; n=85 | -6.0pp; p=0.21; n=100 | 29011 | 29011 |
| R5 RRF + GEN | 100/100 | 100/100 | 47/85 (55.3%; 44.7–65.4) | 76/85 (89.4%; 81.1–94.3) | 63/100 (63.0%; 53.2–71.8) | 27 | 3/3 | +15.3pp; p=0.00235; n=85 | +22.4pp; p=0.000157; n=85 | -3.0pp; p=0.629; n=100 | 33474 | 41293 |
| R5 raw Agent top25 | 100/100 | 100/100 | 43/85 (50.6%; 40.2–61.0) | 71/85 (83.5%; 74.2–89.9) | 61/100 (61.0%; 51.2–70.0) | 27 | 3/3 | +10.6pp; p=0.0352; n=85 | +16.5pp; p=0.00434; n=85 | -5.0pp; p=0.442; n=100 | 33474 | 33474 |
| R0-X retrieval | 100/100 | — | 46/85 (54.1%; 43.6–64.3) | 72/85 (84.7%; 75.6–90.8) | — | — | 0/— | +14.1pp; p=0.00183; n=85 | +17.6pp; p=0.000275; n=85 | — | 1723 | — |
| R0-K retrieval | 100/100 | — | 45/85 (52.9%; 42.4–63.2) | 72/85 (84.7%; 75.6–90.8) | — | — | 0/— | +12.9pp; p=0.00739; n=85 | +17.6pp; p=0.000275; n=85 | — | 2245 | — |
| R0-X Agent | 100/100 | 100/100 | 39/85 (45.9%; 35.7–56.4) | 65/85 (76.5%; 66.4–84.2) | 57/100 (57.0%; 47.2–66.3) | 34 | 0/0 | +5.9pp; p=0.125; n=85 | +9.4pp; p=0.0574; n=85 | -9.0pp; p=0.108; n=100 | 30280 | 30280 |
| R0-K Agent | 100/100 | 100/100 | 43/85 (50.6%; 40.2–61.0) | 71/85 (83.5%; 74.2–89.9) | 58/100 (58.0%; 48.2–67.2) | 29 | 0/0 | +10.6pp; p=0.0225; n=85 | +16.5pp; p=0.000519; n=85 | -8.0pp; p=0.169; n=100 | 25089 | 25089 |

## all 결과
| 칸 | 검색 n | 답 n | hit_all | hit_any | 정확도 | partial | 검색/채점 오류 | Δ hit_all·p | Δ hit_any·p | Δ 정확도·p | 검색/Agent 중앙값(ms) | 답변 경로 중앙값(ms) |
|---|---:|---:|---|---|---|---:|---:|---|---|---|---:|---:|
| A / R0-lite | 300/300 | — | 106/255 (41.6%; 35.7–47.7) | 169/255 (66.3%; 60.3–71.8) | — | — | 0/— | — | — | — | 1732 | — |
| A / top50 | 300/300 | — | 174/255 (68.2%; 62.3–73.6) | 235/255 (92.2%; 88.2–94.9) | — | — | 0/— | +26.7pp; p=6.78e-21; n=255 | +25.9pp; p=2.71e-20; n=255 | — | 1782 | — |
| G1 | 300/300 | 300/300 | 18/255 (7.1%; 4.5–10.9) | 46/255 (18.0%; 13.8–23.2) | 130/300 (43.3%; 37.8–49.0) | 32 | 0/0 | -34.5pp; p=1.47e-25; n=255 | -48.2pp; p=8.88e-33; n=255 | -14.3pp; p=1.8e-08; n=300 | 35 | 2608 |
| G2 | 300/300 | 300/300 | 84/255 (32.9%; 27.5–38.9) | 154/255 (60.4%; 54.3–66.2) | 173/300 (57.7%; 52.0–63.1) | 50 | 0/0 | -8.6pp; p=0.00209; n=255 | -5.9pp; p=0.0674; n=255 | — | 2 | 2683 |
| G2-K | 300/300 | 300/300 | 62/255 (24.3%; 19.5–29.9) | 106/255 (41.6%; 35.7–47.7) | 157/300 (52.3%; 46.7–57.9) | 16 | 0/0 | -17.3pp; p=8.36e-12; n=255 | -24.7pp; p=6.01e-11; n=255 | -5.3pp; p=0.0559; n=300 | 4 | 2268 |
| R0 Agent | 300/300 | 300/300 | 119/255 (46.7%; 40.6–52.8) | 206/255 (80.8%; 75.5–85.1) | 183/300 (61.0%; 55.4–66.3) | 73 | 5/5 | +5.1pp; p=0.0106; n=255 | +14.5pp; p=7.84e-10; n=255 | +3.3pp; p=0.275; n=300 | 41013 | 41013 |
| R1 retrieval | 300/300 | — | 115/255 (45.1%; 39.1–51.2) | 214/255 (83.9%; 78.9–87.9) | — | — | 0/— | +3.5pp; p=0.122; n=255 | +17.6pp; p=2.14e-10; n=255 | — | 3293 | — |
| R1 Agent | 300/300 | 300/300 | 93/255 (36.5%; 30.8–42.5) | 181/255 (71.0%; 65.1–76.2) | 167/300 (55.7%; 50.0–61.2) | 82 | 5/5 | -5.1pp; p=0.0725; n=255 | +4.7pp; p=0.213; n=255 | -2.0pp; p=0.561; n=300 | 30909 | 30909 |
| R2 reference | 300/300 | — | 145/255 (56.9%; 50.7–62.8) | 228/255 (89.4%; 85.0–92.6) | — | — | 0/— | +15.3pp; p=2.15e-10; n=255 | +23.1pp; p=2.48e-15; n=255 | — | 1049 | — |
| R2-in Agent | 300/300 | 300/300 | 121/255 (47.5%; 41.4–53.6) | 215/255 (84.3%; 79.3–88.3) | 182/300 (60.7%; 55.0–66.0) | 76 | 3/3 | +5.9pp; p=0.0107; n=255 | +18.0pp; p=1.04e-11; n=255 | +3.0pp; p=0.253; n=300 | 32948 | 32948 |
| R3 RRF + GEN | 300/300 | 300/300 | 133/255 (52.2%; 46.0–58.2) | 224/255 (87.8%; 83.3–91.3) | 207/300 (69.0%; 63.6–74.0) | 67 | 0/0 | +10.6pp; p=1.4e-06; n=255 | +21.6pp; p=8.05e-16; n=255 | +11.3pp; p=5.38e-06; n=300 | 15 | 44255 |
| R3-tool Agent (S30 연결 검증) | 30/30 | 30/30 | 13/26 (50.0%; 32.1–67.9) | 21/26 (80.8%; 62.1–91.5) | 19/30 (63.3%; 45.5–78.1) | 8 | 1/1 | +7.7pp; p=0.5; n=26 | +7.7pp; p=0.5; n=26 | -3.3pp; p=1; n=30 | 22592 | 22592 |
| R4 Agent | 300/300 | 300/300 | 116/255 (45.5%; 39.5–51.6) | 213/255 (83.5%; 78.5–87.6) | 192/300 (64.0%; 58.4–69.2) | 73 | 1/1 | +3.9pp; p=0.132; n=255 | +17.3pp; p=6.21e-08; n=255 | +6.3pp; p=0.0204; n=300 | 31745 | 31745 |
| R4-X retrieval | 300/300 | — | 111/255 (43.5%; 37.6–49.7) | 200/255 (78.4%; 73.0–83.0) | — | — | 0/— | +2.0pp; p=0.568; n=255 | +12.2pp; p=0.000878; n=255 | — | 213 | — |
| R4-K retrieval | 300/300 | — | 96/255 (37.6%; 31.9–43.7) | 171/255 (67.1%; 61.1–72.5) | — | — | 0/— | -3.9pp; p=0.193; n=255 | +0.8pp; p=0.91; n=255 | — | 210 | — |
| R4-X Agent | 300/300 | 300/300 | 120/255 (47.1%; 41.0–53.2) | 216/255 (84.7%; 79.8–88.6) | 201/300 (67.0%; 61.5–72.1) | 63 | 0/0 | +5.5pp; p=0.0385; n=255 | +18.4pp; p=3.81e-08; n=255 | +9.3pp; p=9.02e-05; n=300 | 28020 | 28020 |
| R4-K Agent | 300/300 | 300/300 | 117/255 (45.9%; 39.9–52.0) | 201/255 (78.8%; 73.4–83.4) | 185/300 (61.7%; 56.1–67.0) | 82 | 0/0 | +4.3pp; p=0.117; n=255 | +12.5pp; p=0.000131; n=255 | +4.0pp; p=0.148; n=300 | 36766 | 36766 |
| R5 RRF + GEN | 300/300 | 300/300 | 135/255 (52.9%; 46.8–59.0) | 221/255 (86.7%; 81.9–90.3) | 199/300 (66.3%; 60.8–71.4) | 72 | 6/6 | +11.4pp; p=4.87e-06; n=255 | +20.4pp; p=9.03e-12; n=255 | +8.7pp; p=0.000862; n=300 | 43552 | 48607 |
| R5 raw Agent top25 | 300/300 | 300/300 | 121/255 (47.5%; 41.4–53.6) | 212/255 (83.1%; 78.1–87.2) | 187/300 (62.3%; 56.7–67.6) | 66 | 6/6 | +5.9pp; p=0.0201; n=255 | +16.9pp; p=1.8e-08; n=255 | +4.7pp; p=0.12; n=300 | 43552 | 43552 |
| R0-X retrieval | 300/300 | — | 129/255 (50.6%; 44.5–56.7) | 222/255 (87.1%; 82.4–90.6) | — | — | 0/— | +9.0pp; p=0.000117; n=255 | +20.8pp; p=3.11e-15; n=255 | — | 1810 | — |
| R0-K retrieval | 300/300 | — | 108/255 (42.4%; 36.4–48.5) | 206/255 (80.8%; 75.5–85.1) | — | — | 0/— | +0.8pp; p=0.878; n=255 | +14.5pp; p=4.48e-06; n=255 | — | 1892 | — |
| R0-X Agent | 300/300 | 300/300 | 117/255 (45.9%; 39.9–52.0) | 205/255 (80.4%; 75.1–84.8) | 190/300 (63.3%; 57.7–68.6) | 77 | 0/0 | +4.3pp; p=0.0266; n=255 | +14.1pp; p=1.01e-07; n=255 | +5.7pp; p=0.0396; n=300 | 25670 | 25670 |
| R0-K Agent | 300/300 | 300/300 | 125/255 (49.0%; 42.9–55.1) | 215/255 (84.3%; 79.3–88.3) | 200/300 (66.7%; 61.2–71.8) | 62 | 0/0 | +7.5pp; p=0.00188; n=255 | +18.0pp; p=3.16e-10; n=255 | +9.0pp; p=0.00182; n=300 | 27074 | 27074 |

## 대응 대조군과의 차이 (동일 문항)
| 칸 | 대조군 | split | hit_all Δ/p/n | hit_any Δ/p/n | accuracy Δ/p/n |
|---|---|---|---|---|---|
| R4-K retrieval | R4-X retrieval | all | -5.9pp; p=0.0167; n=255 | -11.4pp; p=2.49e-05; n=255 | — |
| R4-K retrieval | R4-X retrieval | dev | +4.7pp; p=0.388; n=85 | -8.2pp; p=0.189; n=85 | — |
| R4-K retrieval | R4-X retrieval | test | -11.2pp; p=6.6e-05; n=170 | -12.9pp; p=1.05e-05; n=170 | — |
| R4-K Agent | R4-X Agent | all | -1.2pp; p=0.771; n=255 | -5.9pp; p=0.0275; n=255 | -5.3pp; p=0.0139; n=300 |
| R4-K Agent | R4-X Agent | dev | -2.4pp; p=0.754; n=85 | -10.6pp; p=0.0352; n=85 | -6.0pp; p=0.21; n=100 |
| R4-K Agent | R4-X Agent | test | -0.6pp; p=1; n=170 | -3.5pp; p=0.327; n=170 | -5.0pp; p=0.0525; n=200 |
| R0-K retrieval | R0-X retrieval | all | -8.2pp; p=0.000104; n=255 | -6.3pp; p=0.0113; n=255 | — |
| R0-K retrieval | R0-X retrieval | dev | -1.2pp; p=1; n=85 | +0.0pp; p=1; n=85 | — |
| R0-K retrieval | R0-X retrieval | test | -11.8pp; p=3.59e-05; n=170 | -9.4pp; p=0.00249; n=170 | — |
| R0-K Agent | R0-X Agent | all | +3.1pp; p=0.2; n=255 | +3.9pp; p=0.143; n=255 | +3.3pp; p=0.174; n=300 |
| R0-K Agent | R0-X Agent | dev | +4.7pp; p=0.424; n=85 | +7.1pp; p=0.18; n=85 | +1.0pp; p=1; n=100 |
| R0-K Agent | R0-X Agent | test | +2.4pp; p=0.454; n=170 | +2.4pp; p=0.541; n=170 | +4.5pp; p=0.122; n=200 |
| G2-K | G2 | all | -8.6pp; p=0.000195; n=255 | -18.8pp; p=2.43e-10; n=255 | -5.3pp; p=0.0559; n=300 |
| G2-K | G2 | dev | -14.1pp; p=0.00418; n=85 | -12.9pp; p=0.0127; n=85 | -8.0pp; p=0.0963; n=100 |
| G2-K | G2 | test | -5.9pp; p=0.0309; n=170 | -21.8pp; p=9.33e-09; n=170 | -4.0pp; p=0.291; n=200 |
| R1 Agent | R0 Agent | all | -10.2pp; p=0.000686; n=255 | -9.8pp; p=0.00126; n=255 | -5.3pp; p=0.0559; n=300 |
| R1 Agent | R0 Agent | dev | -15.3pp; p=0.00443; n=85 | -14.1pp; p=0.0169; n=85 | -9.0pp; p=0.0784; n=100 |
| R1 Agent | R0 Agent | test | -7.6pp; p=0.047; n=170 | -7.6pp; p=0.041; n=170 | -3.5pp; p=0.349; n=200 |
| R2-in Agent | R0 Agent | all | +0.8pp; p=0.839; n=255 | +3.5pp; p=0.136; n=255 | -0.3pp; p=1; n=300 |
| R2-in Agent | R0 Agent | dev | +3.5pp; p=0.581; n=85 | +4.7pp; p=0.424; n=85 | -1.0pp; p=1; n=100 |
| R2-in Agent | R0 Agent | test | -0.6pp; p=1; n=170 | +2.9pp; p=0.302; n=170 | +0.0pp; p=1; n=200 |
| R3-tool Agent (S30 연결 검증) | R0 Agent | all | +3.8pp; p=1; n=26 | +3.8pp; p=1; n=26 | +10.0pp; p=0.375; n=30 |
| R3-tool Agent (S30 연결 검증) | R0 Agent | dev | +3.8pp; p=1; n=26 | +3.8pp; p=1; n=26 | +10.0pp; p=0.375; n=30 |
| R3-tool Agent (S30 연결 검증) | R0 Agent | test | — | — | — |
| R3 RRF + GEN | R0 Agent | all | +5.5pp; p=0.000122; n=255 | +7.1pp; p=7.63e-06; n=255 | +8.0pp; p=0.00267; n=300 |
| R3 RRF + GEN | R0 Agent | dev | +2.4pp; p=0.5; n=85 | +10.6pp; p=0.00391; n=85 | +12.0pp; p=0.0169; n=100 |
| R3 RRF + GEN | R0 Agent | test | +7.1pp; p=0.000488; n=170 | +5.3pp; p=0.00391; n=170 | +6.0pp; p=0.073; n=200 |
| R4 Agent | R0 Agent | all | -1.2pp; p=0.728; n=255 | +2.7pp; p=0.349; n=255 | +3.0pp; p=0.262; n=300 |
| R4 Agent | R0 Agent | dev | +1.2pp; p=1; n=85 | +3.5pp; p=0.664; n=85 | +3.0pp; p=0.648; n=100 |
| R4 Agent | R0 Agent | test | -2.4pp; p=0.481; n=170 | +2.4pp; p=0.503; n=170 | +3.0pp; p=0.377; n=200 |
| R5 RRF + GEN | R0 Agent | all | +6.3pp; p=0.00904; n=255 | +5.9pp; p=0.0167; n=255 | +5.3pp; p=0.0479; n=300 |
| R5 RRF + GEN | R0 Agent | dev | +8.2pp; p=0.118; n=85 | +10.6pp; p=0.049; n=85 | +6.0pp; p=0.263; n=100 |
| R5 RRF + GEN | R0 Agent | test | +5.3pp; p=0.0636; n=170 | +3.5pp; p=0.238; n=170 | +5.0pp; p=0.143; n=200 |

## 2단계: 최고 조합의 최종 답변 모델 qwen4-max
이 단계는 1단계 결과로 조합을 선택한 후 같은 dev/test를 재사용한 사후 비교입니다. 독립 test가 아닙니다. 검색·질문 분해·근거·GEN-v1을 유지하고 마지막 모델만 교체, JUDGE-v1/qwen3.8-max는 동일.
| 조합 | split | 채점 n | qwen3.7-plus 정확도 | qwen4-max 정확도 | Δ/p/n (동일 문항) | 실패 수 |
|---|---|---:|---|---|---|---:|
| R3 RRF + GEN | all | 300/300 | 207/300 (69.0%; 63.6–74.0) | 195/300 (65.0%; 59.4–70.2) | -4.0pp; p=0.175; n=300 | 0 |
| R3 RRF + GEN | dev | 100/100 | 69/100 (69.0%; 59.4–77.2) | 61/100 (61.0%; 51.2–70.0) | -8.0pp; p=0.0768; n=100 | 0 |
| R3 RRF + GEN | test | 200/200 | 138/200 (69.0%; 62.3–75.0) | 134/200 (67.0%; 60.2–73.1) | -2.0pp; p=0.672; n=200 | 0 |

선택 근거: 2단계는 16:00 기준 완료된 칸 중 최고였던 R3로 실행. 원본 GEN 캐시 검증 300/300, 예측 생성 비용 USD 1.5701(채점 별도).

## 실행 자원·비용
실행 시작 전/Phase 3 준비 시점 자원: [resources.txt](resources.txt).
| Agent 칸 | dev 동시 실행 범위 | test 동시 실행 범위 |
|---|---|---|
| R0 Agent | 8–32 (wave 5) | 8–32 (wave 9) |
| R1 Agent | 8–32 (wave 5) | 8–32 (wave 9) |
| R2-in Agent | 4–16 (wave 10) | 8–32 (wave 9) |
| R3-tool Agent (S30 연결 검증) | 미확인/미실행 | 미확인/미실행 |
| R4 Agent | 8–32 (wave 4) | 8–32 (wave 8) |
| R4-X Agent | 8–32 (wave 5) | 8–32 (wave 8) |
| R4-K Agent | 8–32 (wave 4) | 8–32 (wave 10) |
| R5 RRF + GEN | 8–32 (wave 7) | 8–32 (wave 9) |
| R5 raw Agent top25 | 8–32 (wave 7) | 8–32 (wave 9) |
| R0-X Agent | 8–32 (wave 6) | 8–32 (wave 23) |
| R0-K Agent | 4–32 (wave 7) | 8–32 (wave 24) |
- R0-X 색인: 상태 success, 문서 동기화 976/976 (원본 미러 문서 목표 976), 기록 시각 2026-12-10T07:24:32.372Z, verify 통과 True, 희소 단독 dev 확인 후보 5개. 근거 `/home/orca/work/qwen-exp/ws/KX-SB/.autorag/refresh-progress.json`, `/home/orca/work/qwen-exp/results/ALL300/R0-X/minsync-verify.json`, `/home/orca/work/qwen-exp/results/ALL300/R0-X/sparse-channel-dev-check.json`.
- R0-K 색인: 상태 success, 문서 동기화 976/976 (원본 미러 문서 목표 976), 기록 시각 2026-12-10T07:19:40.959Z, verify 통과 True, 희소 단독 dev 확인 후보 5개. 근거 `/home/orca/work/qwen-exp/ws/KK-SB/.autorag/refresh-progress.json`, `/home/orca/work/qwen-exp/results/ALL300/R0-K/minsync-verify.json`, `/home/orca/work/qwen-exp/results/ALL300/R0-K/sparse-channel-dev-check.json`.
- 서비스 녹화 보호: 16:32 사전 drain, 16:35–17:10 KST 본 ALL300 Agent 전역 최대 8개 동시 문항, 17:10 이후 adaptive 복귀. 본 실행 부모 PID의 관측 peak lease 8 / 8. 공유 로그의 별도 실행 이벤트 2162건은 제외했습니다.

## 칸별 신규 호출 실측 비용 및 잔여 예상
집계 시각 2026-12-10T17:18:25+09:00; 15:03 이후 실제 provider 응답의 중복 제거된 report.py/audit.py 기준. 과거 S30/F100 재사용 제외 신규 문항 수를 분모로 비용을 계산합니다(진행 중 호출 비용 포함, 보수적). 미등록은 quota stop 이후 확인된 실제 호출 수이며 stop 전 미등록은 추가될 수 있습니다.
| 칸 | dev/test 실측 n | 신규 n | 호출 수 | 입력/출력 토큰 | 추정 USD | USD/신규 문항 | 잔여 n | 잔여 추정 USD | LangSmith 미등록(최소 n) |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| R0 | 100/200 | 270 | 1,984 | 10,344,775/226,850 | 2.5037 | 0.00927 | 0 | 0.000 | 1437 |
| R1 | 100/200 | 271 | 2,808 | 18,610,470/284,497 | 3.3971 | 0.01254 | 0 | 0.000 | 2097 |
| R2 | 100/200 | 270 | 2,132 | 9,574,872/212,885 | 2.3473 | 0.00869 | 0 | 0.000 | 1938 |
| R2-reference | 100/200 | 270 | 270 | 6,793,242/0 | 0.6793 | 0.00252 | 0 | 0.000 | 270 |
| R3 | 100/200 | 270 | 540 | 927,861/45,232 | 0.6372 | 0.00236 | 0 | 0.000 | 418 |
| R3-tool | 30/0 | 0 | 0 | 0/0 | 0.0000 | — | 0 | 0.000 | 0 |
| R4 | 100/200 | 270 | 2,025 | 10,569,599/226,505 | 2.3910 | 0.00886 | 0 | 0.000 | 1394 |
| R4-X | 100/200 | 270 | 2,084 | 10,742,990/224,830 | 2.3970 | 0.00888 | 0 | 0.000 | 1631 |
| R4-K | 100/200 | 270 | 2,310 | 14,776,265/342,068 | 3.1521 | 0.01167 | 0 | 0.000 | 1718 |
| R5 | 100/200 | 300 | 3,218 | 14,216,379/316,070 | 3.6362 | 0.01212 | 0 | 0.000 | 2893 |
| R0-X | 100/200 | 300 | 2,109 | 10,201,004/229,323 | 2.5402 | 0.00847 | 0 | 0.000 | 2109 |
| R0-K | 100/200 | 300 | 2,205 | 11,877,222/311,804 | 2.9310 | 0.00977 | 0 | 0.000 | 2205 |
| G1 | 100/200 | 200 | 420 | 573,647/19,986 | 0.3726 | 0.00186 | 0 | 0.000 | 0 |
| G2 | 100/200 | 200 | 400 | 516,831/23,010 | 0.3666 | 0.00183 | 0 | 0.000 | 0 |
| G2-K | 100/200 | 200 | 400 | 418,124/15,569 | 0.2767 | 0.00138 | 0 | 0.000 | 0 |
| R3-Q4 | 100/200 | 300 | 600 | 1,085,593/94,961 | 2.1493 | 0.00716 | 0 | 0.000 | 600 |
잔여 예상은 현재 문항당 비용을 동일하게 적용한 산술 추정입니다. R0-X/K 미실행 시 R0 대용 추정. R3-tool은 S30 연결 검증 범위로 종료. 실제 청구·키 잔액은 미확인.
본 ALL300 신규 실험 호출 비용 합계 추정 USD 29.7774. 보정된 전체 당일(다른 실험/서비스/준비 호출 포함): 40,558 호출, 입력 218,718,098/출력 5,514,291 토큰, 추정 USD 114.2263. 기존 중첩 원장 중복 보정 전후: 15:23:00 USD 27.1290 → 15:23:47 USD 12.3793 (집계 시각 상이). [사용량 도구 변경](usage-tools-change.md).
- 별도 호출자 exp:judge-v2: 당일 2,296호출, 추정 USD 60.5031. 본 ALL300 실험 소계에 포함하지 않습니다.
- R3 dev n=100: 추가 GEN/채점 정가 추정 USD 0.002246/문항, 공유 R0 Agent를 포함한 평가 경로 정가 추정 USD 0.025881/문항(usage 미확인 2호출). 실제 공용 사용액에 공유 R0를 중복 더하지 않습니다. 근거 `/home/orca/work/qwen-exp/results/ALL300/R3/dev.stats.json`.
- R3 test n=200: 추가 GEN/채점 정가 추정 USD 0.002427/문항, 공유 R0 Agent를 포함한 평가 경로 정가 추정 USD 0.013575/문항(usage 미확인 4호출). 실제 공용 사용액에 공유 R0를 중복 더하지 않습니다. 근거 `/home/orca/work/qwen-exp/results/ALL300/R3/test.stats.json`.

최근 사용량 스냅샷: `{"at": "2026-12-10T17:18:31+09:00", "estimated_usd": "114.80325207", "threshold_usd": null, "missing_usage_calls": 311, "unknown_cost_estimate_usd": "0.8817497627622740294379136620", "unknown_estimation": "mean priced-call USD × missing usage count, separate"}`. 가격 출처: 사용량 report.py의 Alibaba Cloud Singapore International 단가. 실제 청구는 미확인.

## 증거 파일
아래 파일의 실제 행을 검증하고 합산했습니다. [aggregate.json](aggregate.json)에 파일 SHA-256/문항 수, Wilson 구간, discordant pair counts, 비교 n을 기록했습니다.
| 파일 | 검증 행 n |
|---|---:|
| `/home/orca/work/qwen-exp/results/A/dev.top50.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/A/dev.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/A/test.retrieval.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/A/test.top50.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/G1/dev.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/G1/dev.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/G1/test.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/G1/test.retrieval.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/G2-K/dev.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/G2-K/dev.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/G2-K/test.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/G2-K/test.retrieval.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/G2/dev.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/G2/dev.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/G2/test.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/G2/test.retrieval.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-K/dev.agent.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-K/dev.agent.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-K/dev.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-K/test.agent.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-K/test.agent.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-K/test.retrieval.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-X/dev.agent.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-X/dev.agent.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-X/dev.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-X/test.agent.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-X/test.agent.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R0-X/test.retrieval.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R0/dev.agent.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R0/dev.agent.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R0/test.agent.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R0/test.agent.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R1/dev.agent.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R1/dev.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R1/dev.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R1/test.agent.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R1/test.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R1/test.retrieval.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R2/dev.agent.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R2/dev.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R2/dev.reference.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R2/test.agent.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R2/test.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R2/test.reference.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R3-Q4/dev.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R3-Q4/test.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R3/dev.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R3/dev.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R3/test.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R3/test.retrieval.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-K/dev.agent.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-K/dev.agent.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-K/dev.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-K/test.agent.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-K/test.agent.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-K/test.retrieval.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-X/dev.agent.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-X/dev.agent.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-X/dev.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-X/test.agent.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-X/test.agent.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R4-X/test.retrieval.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R4/dev.agent.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R4/dev.agent.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R4/test.agent.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R4/test.agent.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R5/dev.agent.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R5/dev.agent.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R5/dev.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/ALL300/R5/test.agent.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R5/test.agent.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/ALL300/R5/test.judged.jsonl` | 200 |
| `/home/orca/work/qwen-exp/results/G1/f100.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/G1/f100.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/G2-K/f100.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/G2-K/f100.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/G2/f100.judged.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/G2/f100.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/R0/s30.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R0/s30.judged.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R1/s30.jsonl` | 29 |
| `/home/orca/work/qwen-exp/results/R1/s30.judged.jsonl` | 29 |
| `/home/orca/work/qwen-exp/results/R2/reference.s30.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R2/s30.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R2/s30.judged.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R3-tool/s30.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R3-tool/s30.judged.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R3/s30.judged.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R3/s30.retrieval.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R4-K/f100.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/R4-K/s30.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R4-K/s30.judged.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R4-X/f100.retrieval.jsonl` | 100 |
| `/home/orca/work/qwen-exp/results/R4-X/s30.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R4-X/s30.judged.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R4/s30.jsonl` | 30 |
| `/home/orca/work/qwen-exp/results/R4/s30.judged.jsonl` | 30 |

검증 문제: 없음(질문 ID, 근거 파일 집합, hit 재계산).

## BUG-001 — 요청 추적 연결 (이후 과제)
독립 QA(`qa/independent-1610` 23bf4aa, `docs/12-qa/runs/2026-12-10-independent.md`)에서 애플리케이션 요청 추적 식별자와 사용량 원장의 일치가 0/21건으로 재현됐습니다. 17:20 KST 사용량 프록시 원장에서도 `trace_id` 기록 0건을 확인했습니다. `proxy.py`에는 CN-05 헤더 기록 변경 및 mock 회귀 검증(10/10)이 준비됐지만 기존 프로세스가 변경 전 코드로 실행 중입니다. 당시 활성 프록시 연결 약 60개이고 2차 실험 보호가 우선이라는 코디네이터 승인(msg_b620206cb60f)에 따라 재시작하지 않았습니다. 이후 작업은 활성 요청이 없는 시점에 통합/QA 담당자에게 30초 전 알린 뒤 현재 프록시 프로세스를 정상 종료하고 동일 환경에서 `python3 -B proxy.py`로 재시작, `GET http://127.0.0.1:18765/healthz`와 relay HTTP200을 확인한 후 통합 서비스에 새 요청 1건을 보내 응답의 `requestTraceId`와 신규 `usage.jsonl` 행의 `trace_id`가 정확히 동일한지 및 기록 시각을 확인하는 것입니다. 실제 연결 검증 전에는 해결로 표시하지 않습니다.
