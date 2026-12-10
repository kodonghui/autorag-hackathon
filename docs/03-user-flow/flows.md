# 사용자 흐름 (오늘 범위)

> 상태: 초안(체크포인트 전)

상태: 초안 2차(2026-12-10 14:55). 체크포인트 대기. 이 저장소 순서로는 새 04임([단계 순서](../ORDER.md)). 근거: [도메인](../01-domain/domain.md) 2절 타임라인(체크포인트 1 통과, [DEC-010~013](../decisions.md)), [요구사항](../02-prd/requirements.md) REQ-001~032, [정책](../02-prd/policies.md), [변경: LangGraph](../changes/2026-12-10-langgraph.md). 화면 ID(SCR)는 [사이트맵](../05-wireframe/sitemap.yaml).

- 1차 초안(FL-01 한 장)에서 바뀐 것: FL-01은 한 바퀴 개요로 두고, 역할별 흐름 FL-02~FL-05를 나눔. 단계마다 REQ·SCR을, 판단마다 POL을 붙임. 알파봇·베타봇은 LangGraph.js 그래프이고(REQ-031), 알파봇은 작업본 색인, 베타봇은 승인본 색인으로 AutoRAG Agent를 부름([DEC-017·018](../decisions.md)). 그래프는 서버 안 구현이라 사용자가 보는 단계는 같고, 그래프의 끝(답·모름·범위 밖·실패, 근거 찾음·A에게 넘김)이 화면 분기가 됨.
- 역할은 로그인 없이 화면 위 역할 전환 버튼으로 바꾸고, 버튼이 요청마다 `X-Role` 헤더를 보냄(REQ-001, POL-DEV-01). 서버가 요청마다 역할·건·상태를 검사함.
- 시연 건은 PJ-018([DEC-003](../decisions.md)). 예시 값: 장비 수량 5(4/2) → 6(4/5) 최신본 후보, 발주 번호는 자료에서 찾음, 다음 정기 점검 날짜·담당은 A에게 질문, 남은 이슈는 A가 '없음'으로 확인([DEC-008](../decisions.md)).

## 흐름 목록

| ID | 흐름 | 누가 | 끝 | REQ | SCR |
| --- | --- | --- | --- | --- | --- |
| FL-01 | 인수인계 한 바퀴 A → C → B (개요, 시연 영상 순서) | A·C·B | B가 같은 질문을 다시 해 v2 기준 새 답을 받음 | REQ-001~029, REQ-031, REQ-032 | SCR-01~SCR-07 |
| FL-02 | A: 자료 올리기부터 승인 요청까지 | A, 알파봇 | 승인 요청됨(수정 잠김) | REQ-002~011, REQ-024, REQ-031 | SCR-01, SCR-02 |
| FL-03 | C: 검토 버전 승인 또는 반려 | C | 승인본 v1 공개, 패키지 v1 준비됨 또는 실패 / 반려되어 작성 중 | REQ-012, REQ-013, REQ-023, REQ-025, REQ-027 | SCR-03, SCR-07 |
| FL-04 | B: 승인본 보기, 베타봇 질문, 문의 | B, 베타봇 | 근거 붙은 답 / 범위 밖 안내 / 실패와 다시 하기 / 문의 등록됨 | REQ-014~019, REQ-024, REQ-026, REQ-028, REQ-031 | SCR-05, SCR-06 |
| FL-05 | C 답변 완료 → 새 승인본 → B 지식 갱신 | C, B | B가 v2 기준 새 답을 받음 | REQ-019~023, REQ-025, REQ-027 | SCR-04, SCR-05, SCR-06 |

## FL-01 인수인계 한 바퀴: A → C → B

- 시작: PJ-018 건 하나가 열려 있음. 화면 위 역할 전환으로 A·C·B를 바꿔 가며 진행.
- 끝: B가 같은 질문을 다시 해서 v2 승인본 기준 새 답을 받음.
- 시연 영상은 이 순서를 따름: SCR-01 → SCR-02 → SCR-03 → SCR-05 → SCR-06 → SCR-04 → SCR-06.

```mermaid
---
config:
  flowchart:
    curve: step
    wrappingWidth: 240
---
flowchart TD
  %% legend: below
  subgraph A["A 전임자"]
    A1["자료 올리기<br/>수집 끝내기"] e1@--> A2[["가리기·색인<br/>값 추출"]]
    A2 e2@--> A3[["알파봇 초안"]]
    A3 e3@--> A4{"보완 질문?"}
    A4 e4@-->|예| A5["질문에 답하기<br/>값 고치기"]
    A5 e5@--> A3
    A4 e6@-->|아니요| A6["승인 요청<br/>수정 잠김"]
  end
  subgraph C["C 상급자"]
    C1{"승인?"}
    C1 e7@-->|반려·사유| A3
    C1 e8@==>|승인| C2[("승인본 v1<br/>패키지 v1")]
    C3["문의 답변<br/>완료=승인"] e9@==> C4[("승인본 v2<br/>패키지 v2")]
  end
  subgraph B["B 후임자"]
    B1["승인본 보기<br/>내려받기"] e10@--> B2[["베타봇 질문"]]
    B2 e11@--> B3{"근거 있음?"}
    B3 e12@-->|예| B4(["근거 붙은 답"])
    B3 e13@-->|아니요| B5{"C에게 문의?"}
    B5 e14@-->|문의하기| B6["C에게 문의"]
    B5 e15@-->|안 함| B2
    B7@{ shape: doc, label: "지식 갱신<br/>표시" } e16@--> B8(["같은 질문<br/>v2 새 답"])
  end
  A6 e17@--> C1
  C2 e18@==> B1
  B6 e19@--> C3
  C4 e20@==> B7

  classDef term fill:#e7f5ff,stroke:#1c7ed6,color:#212529
  classDef doc fill:#fff9db,stroke:#e67700,color:#212529
  classDef store fill:#e6fcf5,stroke:#0c8599,color:#212529
  classDef proc fill:#f8f9fa,stroke:#495057,color:#212529
  classDef decide fill:#f3f0ff,stroke:#7048e8,color:#212529
  classDef llm fill:#fff0f6,stroke:#c2255c,stroke-width:2px,color:#212529
  classDef write stroke:#e8590c,stroke-width:3px
  classDef read stroke:#1971c2,stroke-width:3px
  classDef pass stroke:#868e96,stroke-width:1.5px
  class A1,A5,A6,B1,B6,C3 proc
  class A2,A3,B2 llm
  class A4,C1,B3,B5 decide
  class C2,C4 store
  class B7 doc
  class B4,B8 term
  class e8,e9 write
  class e18,e20 read
  class e1,e2,e3,e4,e5,e6,e7,e10,e11,e12,e13,e14,e15,e16,e17,e19 pass
```

| 범례 | 뜻 |
| --- | --- |
| 회색 사각형 | 사람이 하는 단계 |
| 분홍 이중 테두리 | 알파봇·베타봇(LangGraph.js 그래프)이 Qwen·AutoRAG Agent를 부르는 단계 |
| 보라 마름모 | 판단 |
| 초록 원통 | 승인본 저장 |
| 노랑 문서 | 앱 안 알림 |
| 파랑 둥근 상자 | 끝 |
| 주황 굵은 선 / 파랑 굵은 선 / 회색 선 | 승인본에 쓰기 / 승인본 읽기 / 그 밖의 이동 |

| 단계 | REQ | SCR | 판단 정책 |
| --- | --- | --- | --- |
| A1 자료 올리기·수집 끝내기 | REQ-002, REQ-003 | SCR-01 | |
| A2 가리기·색인·값 추출 | REQ-004~007, REQ-032 | SCR-01 | |
| A3 알파봇 초안 | REQ-008, REQ-031 | SCR-02 | |
| A4 보완 질문? | REQ-008 | SCR-02 | POL-KNW-07, POL-KNW-11, POL-KNW-02 |
| A5 질문에 답하기·값 고치기 | REQ-007, REQ-009 | SCR-02 | |
| A6 승인 요청 | REQ-010, REQ-011 | SCR-02 | |
| C1 승인? | REQ-012, REQ-013 | SCR-03 | POL-CASE-04, POL-CASE-05, POL-CASE-07 |
| C2 승인본 v1·패키지 v1 | REQ-012, REQ-023 | SCR-03 | |
| B1 승인본 보기·내려받기 | REQ-014, REQ-015, REQ-023 | SCR-05 | |
| B2 베타봇 질문 | REQ-016, REQ-026, REQ-031 | SCR-06 | |
| B3 근거 있음? | REQ-016~018, REQ-024 | SCR-06 | POL-BOT-01, POL-BOT-02, POL-DEV-03 |
| B5 C에게 문의? | REQ-018, REQ-019 | SCR-06 | POL-BOT-02, POL-KNW-05 |
| C3 문의 답변 완료 | REQ-020, REQ-021 | SCR-04 | POL-KNW-06 |
| C4 승인본 v2·패키지 v2 | REQ-020, REQ-023 | SCR-04 | |
| B7 지식 갱신 표시 | REQ-022 | SCR-05, SCR-06 | |
| B8 같은 질문, v2 새 답 | REQ-016, REQ-020 | SCR-06 | |

- FL-01은 개요라 B3의 '범위 밖'·'실패' 분기는 FL-04에 그림.

## FL-02 A: 자료 올리기부터 승인 요청까지

Serves: REQ-002~011, REQ-024, REQ-031, REQ-032

```mermaid
---
config:
  flowchart:
    curve: step
    wrappingWidth: 240
---
flowchart TD
  %% legend: below
  S1["A 역할로 전환<br/>자료 수집 화면"] f1@--> S2["파일 올리기"]
  S2 f2@--> D1{"읽히는 형식?"}
  D1 f3@-->|아니요| S3["지원하지 않음<br/>파일별 표시"]
  S3 f4@--> S2
  D1 f5@-->|예| S4["자료 수집 끝내기"]
  S4 f6@--> S5[["가리기·색인<br/>값·날짜·출처 추출"]]
  S5 f7@--> D2{"처리 성공?"}
  D2 f8@-->|실패| S6["실패 표시<br/>다시 하기"]
  S6 f9@--> S5
  D2 f10@-->|성공| S7[["알파봇 그래프<br/>작업본 색인 검색"]]
  S7 f11@--> D3{"빈칸 근거?"}
  D3 f12@-->|찾음| S8["근거로 채움<br/>출처 표시"]
  D3 f13@-->|못 찾음| S9["A에게 보완 질문"]
  S9 f14@--> S10["답하기 또는 모름"]
  S8 f15@--> S11["최신본 후보 확인<br/>값 고치기"]
  S10 f16@--> S11
  S11 f17@--> D4{"필수 항목 다 참?"}
  D4 f18@-->|아니요| S12["승인 요청 거절<br/>빈 항목 표시"]
  S12 f19@--> S9
  D4 f20@-->|예| E1(["승인 요청됨<br/>수정 잠김"])

  classDef term fill:#e7f5ff,stroke:#1c7ed6,color:#212529
  classDef proc fill:#f8f9fa,stroke:#495057,color:#212529
  classDef decide fill:#f3f0ff,stroke:#7048e8,color:#212529
  classDef llm fill:#fff0f6,stroke:#c2255c,stroke-width:2px,color:#212529
  classDef pass stroke:#868e96,stroke-width:1.5px
  class S1,S2,S3,S4,S6,S8,S9,S10,S11,S12 proc
  class S5,S7 llm
  class D1,D2,D3,D4 decide
  class E1 term
  class f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f11,f12,f13,f14,f15,f16,f17,f18,f19,f20 pass
```

| 범례 | 뜻 |
| --- | --- |
| 회색 사각형 | 사람이 하는 단계, 또는 화면에 보이는 결과 |
| 분홍 이중 테두리 | 서버 처리·알파봇 그래프(Qwen·AutoRAG Agent 호출, LangSmith 추적은 가린 텍스트만) |
| 보라 마름모 | 판단 |
| 파랑 둥근 상자 | 끝 |

| 단계 | REQ | SCR | 판단 정책 |
| --- | --- | --- | --- |
| S1 A 역할로 전환 | REQ-001 | 공통 바, SCR-01 | |
| S2 파일 올리기 | REQ-002 | SCR-01 | |
| D1 읽히는 형식? | REQ-002 | SCR-01 | 구현 범위 표(xlsx·docx·pdf·eml·hwpx·pptx) |
| S4 자료 수집 끝내기 | REQ-003 | SCR-01 | POL-KNW-04 |
| S5 가리기·색인·추출 | REQ-004~007, REQ-032 | SCR-01 | POL-DATA-02, POL-DATA-04, POL-DATA-08, POL-DEV-06 |
| D2 처리 성공? | REQ-024 | SCR-01 | POL-DEV-03 |
| S7 알파봇 그래프 | REQ-008, REQ-031 | SCR-02 | |
| D3 빈칸 근거? | REQ-008 | SCR-02 | POL-KNW-07, POL-KNW-02(날짜 없음·같은 날짜는 질문) |
| S9·S10 보완 질문·답 | REQ-008 | SCR-02(보완 질문 패널) | POL-KNW-11 |
| S11 최신본 후보 확인·값 고치기 | REQ-007, REQ-009, REQ-027 | SCR-02 | POL-KNW-01, POL-KNW-09, POL-KNW-10 |
| D4 필수 항목 다 참? | REQ-010 | SCR-02 | POL-CASE-03('모름'은 안 찬 것) |
| E1 승인 요청됨 | REQ-011, REQ-027 | SCR-02 | POL-CASE-04, POL-DEV-02 |

## FL-03 C: 검토 버전 승인 또는 반려

Serves: REQ-012, REQ-013, REQ-023, REQ-025, REQ-027

```mermaid
---
config:
  flowchart:
    curve: step
    wrappingWidth: 240
---
flowchart TD
  %% legend: below
  T1["C 역할로 전환<br/>검토 화면"] g1@--> T2["검토 버전 읽기<br/>값·출처·최신본 근거"]
  T2 g2@--> D1{"승인?"}
  D1 g3@-->|반려| T3["반려 사유 쓰기"]
  T3 g4@--> D2{"사유 있음?"}
  D2 g5@-->|없음| T3
  D2 g6@-->|있음| E1(["작성 중으로 돌아감<br/>A에게 사유 보임"])
  D1 g7@==>|승인| T4[("승인본 v1 확정<br/>B 공개")]
  T4 g8@--> T5[["패키지 v1 만들기<br/>승인본 v1 색인"]]
  T5 g9@--> D3{"패키지 성공?"}
  D3 g10@-->|성공| E2(["패키지 v1 준비됨"])
  D3 g11@-->|실패| T6["실패 표시<br/>승인은 그대로"]
  T6 g12@--> T7["다시 만들기"]
  T7 g13@--> T5

  classDef term fill:#e7f5ff,stroke:#1c7ed6,color:#212529
  classDef store fill:#e6fcf5,stroke:#0c8599,color:#212529
  classDef proc fill:#f8f9fa,stroke:#495057,color:#212529
  classDef decide fill:#f3f0ff,stroke:#7048e8,color:#212529
  classDef llm fill:#fff0f6,stroke:#c2255c,stroke-width:2px,color:#212529
  classDef write stroke:#e8590c,stroke-width:3px
  classDef pass stroke:#868e96,stroke-width:1.5px
  class T1,T2,T3,T6,T7 proc
  class T5 llm
  class T4 store
  class D1,D2,D3 decide
  class E1,E2 term
  classDef read stroke:#1971c2,stroke-width:3px
  class g7 write
  class g8 read
  class g1,g2,g3,g4,g5,g6,g9,g10,g11,g12,g13 pass
```

| 범례 | 뜻 |
| --- | --- |
| 회색 사각형 | 사람이 하는 단계, 또는 화면에 보이는 결과 |
| 분홍 이중 테두리 | 서버 처리(패키지 만들기, 승인본 색인) |
| 초록 원통 | 승인본 저장 |
| 보라 마름모 | 판단 |
| 파랑 둥근 상자 | 끝 |
| 주황 굵은 선 | 승인본에 쓰기 |

| 단계 | REQ | SCR | 판단 정책 |
| --- | --- | --- | --- |
| T1 C 역할로 전환 | REQ-001 | 공통 바, SCR-03 | |
| T2 검토 버전 읽기 | REQ-011 | SCR-03 | POL-DEV-02 |
| D1 승인? | REQ-012, REQ-013 | SCR-03 | POL-CASE-04(가장 최근 요청만) |
| T3·D2 반려 사유 | REQ-013, REQ-027 | SCR-03(반려 대화상자) | POL-CASE-05 |
| T4 승인본 v1 확정·B 공개 | REQ-012, REQ-027 | SCR-03 | POL-CASE-07(한 트랜잭션) |
| T5 패키지·승인본 색인 | REQ-012, REQ-023 | SCR-03 버전 목록 | POL-PKG-01, POL-PKG-02, [DEC-018](../decisions.md) |
| D3·T6·T7 패키지 실패·다시 만들기 | REQ-024, REQ-025 | SCR-03 버전 목록 | POL-CASE-07, POL-DEV-03 |

## FL-04 B: 승인본 보기, 베타봇 질문, 문의

Serves: REQ-014~019, REQ-024, REQ-026, REQ-028, REQ-031

```mermaid
---
config:
  flowchart:
    curve: step
    wrappingWidth: 240
---
flowchart TD
  %% legend: below
  U1["B 역할로 전환<br/>인수인계서 화면"] h1@--> D1{"승인본 있음?"}
  D1 h2@-->|없음| E1(["아직 승인된<br/>인수인계서 없음"])
  D1 h3@-->|있음| U2["승인본 vN 보기<br/>md·패키지 내려받기"]
  U2 h4@--> U3["베타봇에 질문"]
  U3 h5@--> U4[["베타봇 그래프<br/>승인본 색인 검색 → Qwen"]]
  U4 h6@--> D2{"그래프 끝?"}
  D2 h7@-->|답| E2(["근거·버전 붙은 답"])
  D2 h8@-->|범위 밖| E3(["업무 질문만<br/>답할 수 있어요"])
  D2 h9@-->|실패| U5["실패 표시<br/>다시 하기"]
  U5 h10@--> U4
  D2 h11@-->|모름| D3{"C에게 문의?"}
  D3 h12@-->|안 함| E4(["기록 없음"])
  D3 h13@-->|문의하기| U6[["Qwen 문의 초안"]]
  U6 h14@--> E5(["문의 등록됨<br/>C가 받음"])

  classDef term fill:#e7f5ff,stroke:#1c7ed6,color:#212529
  classDef proc fill:#f8f9fa,stroke:#495057,color:#212529
  classDef decide fill:#f3f0ff,stroke:#7048e8,color:#212529
  classDef llm fill:#fff0f6,stroke:#c2255c,stroke-width:2px,color:#212529
  classDef pass stroke:#868e96,stroke-width:1.5px
  class U1,U2,U3,U5 proc
  class U4,U6 llm
  class D1,D2,D3 decide
  class E1,E2,E3,E4,E5 term
  class h1,h2,h3,h4,h5,h6,h7,h8,h9,h10,h11,h12,h13,h14 pass
```

| 범례 | 뜻 |
| --- | --- |
| 회색 사각형 | 사람이 하는 단계, 또는 화면에 보이는 결과 |
| 분홍 이중 테두리 | 베타봇 그래프(AutoRAG Agent·Qwen 호출, LangSmith 추적은 가린 텍스트만) |
| 보라 마름모 | 판단 |
| 파랑 둥근 상자 | 끝 |

| 단계 | REQ | SCR | 판단 정책 |
| --- | --- | --- | --- |
| U1 B 역할로 전환 | REQ-001 | 공통 바, SCR-05 | |
| D1 승인본 있음? | REQ-014 | SCR-05, SCR-06 | POL-CASE-13 |
| U2 승인본 보기·내려받기 | REQ-015, REQ-023, REQ-028 | SCR-05 | POL-DEV-02, POL-PKG-05 |
| U3·U4 질문, 베타봇 그래프 | REQ-016, REQ-026, REQ-031, REQ-032 | SCR-06 | POL-BOT-03, POL-BOT-06 |
| D2 그래프 끝? | REQ-016, REQ-017, REQ-018, REQ-024 | SCR-06 | POL-BOT-01, POL-BOT-02, POL-DEV-03, [DEC-020](../decisions.md)(범위 판단은 Qwen, 모름은 근거 없음 규칙) |
| U5 실패·다시 하기 | REQ-024 | SCR-06 | POL-DEV-03(실패는 모름이 아니고 문의를 권하지 않음) |
| D3 C에게 문의? | REQ-018 | SCR-06 | POL-BOT-02, [DEC-012](../decisions.md)(모름 뒤에만) |
| U6·E5 문의 초안·등록 | REQ-018, REQ-019 | SCR-06 | POL-KNW-05 |

## FL-05 C 답변 완료 → 새 승인본 → B 지식 갱신

Serves: REQ-019~023, REQ-025, REQ-027

```mermaid
---
config:
  flowchart:
    curve: step
    wrappingWidth: 240
---
flowchart TD
  %% legend: below
  V1["C 역할로 전환<br/>문의함"] k1@--> V2["문의 읽기<br/>답 쓰기"]
  V2 k2@--> D1{"기존 항목?"}
  D1 k3@-->|예| V3["항목 고르기<br/>변경 이유"]
  D1 k4@-->|아니요| V4["새 질문·답 행"]
  V3 k5@--> V5["답변 완료"]
  V4 k6@--> V5
  V5 k7@==> V6[("승인본 v2<br/>색인 v2")]
  V6 k8@--> V7[["패키지 v2 만들기"]]
  V6 k9@--> V8@{ shape: doc, label: "B 화면<br/>지식 갱신 표시" }
  V8 k10@--> V9["B가 같은 질문"]
  V9 k11@==> E1(["C 답변 근거<br/>v2 새 답"])

  classDef term fill:#e7f5ff,stroke:#1c7ed6,color:#212529
  classDef doc fill:#fff9db,stroke:#e67700,color:#212529
  classDef store fill:#e6fcf5,stroke:#0c8599,color:#212529
  classDef proc fill:#f8f9fa,stroke:#495057,color:#212529
  classDef decide fill:#f3f0ff,stroke:#7048e8,color:#212529
  classDef llm fill:#fff0f6,stroke:#c2255c,stroke-width:2px,color:#212529
  classDef write stroke:#e8590c,stroke-width:3px
  classDef read stroke:#1971c2,stroke-width:3px
  classDef pass stroke:#868e96,stroke-width:1.5px
  class V1,V2,V3,V4,V5,V9 proc
  class V7 llm
  class V6 store
  class V8 doc
  class D1 decide
  class E1 term
  class k7 write
  class k8,k9 read
  class k1,k2,k3,k4,k5,k6,k10,k11 pass
```

| 범례 | 뜻 |
| --- | --- |
| 회색 사각형 | 사람이 하는 단계 |
| 분홍 이중 테두리 | 서버 처리(패키지 만들기) |
| 초록 원통 | 승인본 저장 |
| 노랑 문서 | 앱 안 알림 |
| 보라 마름모 | 판단 |
| 파랑 둥근 상자 | 끝 |
| 주황 굵은 선 / 파랑 굵은 선 / 회색 선 | 승인본에 쓰기 / 승인본 읽기 / 그 밖의 이동 |

| 단계 | REQ | SCR | 판단 정책 |
| --- | --- | --- | --- |
| V1·V2 문의함, 답 쓰기 | REQ-019 | SCR-04 | POL-KNW-05 |
| D1 기존 항목? | REQ-020 | SCR-04 | 확정 질문 6([DEC-001](../decisions.md)) |
| V5 답변 완료 | REQ-020, REQ-021, REQ-025, REQ-027 | SCR-04 | POL-KNW-06, POL-CASE-08(답변 완료 = 승인, 별도 승인 없음) |
| V6 승인본 v2·색인 v2 | REQ-020, REQ-021 | SCR-04 | POL-CASE-01, [DEC-018](../decisions.md) |
| V7 패키지 v2 | REQ-023 | SCR-05 | POL-PKG-02 |
| V8 지식 갱신 표시 | REQ-022 | 공통 바(B), SCR-05, SCR-06 | POL-NTF-02, POL-NTF-03 |
| V9·E1 같은 질문, v2 새 답 | REQ-016 | SCR-06 | POL-BOT-03(근거 'C 답변'·버전 v2) |

## 색인 전환과 재시도

- FL-03/05: 승인본은 즉시 공개하되 색인과 패키지는 독립 작업이다. 최신 색인 준비 중 또는 실패 시 직전 ready 승인본 색인으로만 답하고 실제 답변 버전과 최신 승인본 버전을 함께 표시한다. 최초 v1 색인이 준비되지 않으면 질문은 준비 중/실패로 표시하며 문의를 권하지 않는다. C가 승인본 색인·패키지 실패를 재시도한다. A는 자료·알파봇 실패, B는 질문·문의 초안 실패를 재시도한다.
- FL-04: 범위 판단 뒤 검색하며 근거 없음이 확인되면 즉시 모름으로 끝낸다. 도구 호출 상한(초안 3회/질문, 재시도 포함)을 넘기지 않는다. 실패는 모름과 구분한다.
- FL-05: v2 색인이 ready가 된 뒤 같은 질문에 v2 근거를 표시한다.
- SCR-07은 C 버전·색인·패키지 관리 화면이다.

## 예외 경로

| ID | 상황 | 처리 | 흐름 | REQ | SCR 상태 |
| --- | --- | --- | --- | --- | --- |
| FL-01-E1 | 읽히지 않는 형식(jpg·png·html) 업로드 | 받지 않고 파일별 '지원하지 않는 형식' 안내 | FL-02 D1 | REQ-002 | SCR-01#error |
| FL-01-E2 | 필수 항목이 비었거나 '모름'인데 승인 요청 | 거절하고 빈 항목 표시 | FL-02 D4 | REQ-010 | SCR-02#error |
| FL-01-E3 | 승인 대기 중 A가 수정 시도 | 잠금 안내, 수정 안 됨 | FL-02 E1 | REQ-011 | SCR-02#permission |
| FL-01-E4 | Qwen·AutoRAG Agent·색인 시간 초과·오류 | 재시도 뒤 '실패'와 다시 하기. '모름'과 다르게 보여 줌 | FL-02 D2, FL-04 D2 | REQ-024 | SCR-01#error, SCR-02#error, SCR-06#error |
| FL-01-E5 | 역할이 맞지 않는 동작(예: B가 승인) | 서버가 거절(403) | 모든 흐름 | REQ-001 | 각 화면 #permission |
| FL-01-E6 | 반려 사유 없이 반려 | 거절, 사유 칸 옆 안내 | FL-03 D2 | REQ-013 | SCR-03#error |
| FL-01-E7 | 업무와 무관한 질문 | '이 인수인계 업무에 대한 질문만 답할 수 있어요', 문의 권하지 않음 | FL-04 D2 | REQ-017 | SCR-06#normal(범위 밖 답) |
| FL-01-E8 | 승인 전 B의 열람·질문·내려받기 | 서버 거절(403), 화면은 '아직 승인된 인수인계서가 없음' | FL-04 D1 | REQ-014 | SCR-05#empty, SCR-06#permission |
| FL-01-E9 | 자료 수집을 끝낸 뒤 업로드 | 거절, 올리기 꺼짐 | FL-02 S4 | REQ-003 | SCR-01#permission |
| FL-01-E10 | 패키지 생성 실패 | 승인은 유지, 패키지는 '실패'와 다시 만들기(C) | FL-03 D3 | REQ-012, REQ-023 | SCR-03#normal(버전 목록), SCR-05#normal(내려받기 꺼짐) |
| FL-01-E11 | 가장 최근 요청이 아닌 검토 버전을 승인(다른 탭에서 이미 처리) | 409, 다시 불러오기 | FL-03 D1 | REQ-013, REQ-025 | SCR-03#stale |
| FL-01-E12 | 같은 답변 완료가 두 번 들어옴 | 새 버전은 한 번만, 같은 결과를 돌려줌 | FL-05 V5 | REQ-021, REQ-025 | SCR-04#normal |
| FL-01-E13 | B가 화면을 연 사이 새 승인본이 생김 | 지식 갱신 표시, 다시 불러오면 새 버전 | FL-05 V8 | REQ-022 | SCR-05#stale, SCR-06#stale |

## 점검

- 모든 '포함' REQ가 흐름 하나 이상에 나옴: REQ-001~029, REQ-031, REQ-032 모두 위 표에 있음(아래 명령으로 셈).
- 흐름에 없는 REQ: REQ-030(전임자 부재 시 C 대신 작성)은 '시간 나면'이고 타임라인에서 뺌([DEC-013](../decisions.md)). REQ-026(호출 기록)·REQ-027(감사 기록)·REQ-028(건 ID 제한)·REQ-032(LangSmith)는 사용자 단계가 아니라 서버 규칙이라 단계 표에만 붙임. REQ-029(검증 6개)는 QA에서 FL-02~FL-05로 걸음.
- 판단마다 POL을 적음. 단, FL-02 D1(형식)은 POL이 아니라 구현 범위 표와 REQ-002가 정함. FL-05 D1(기존 항목?)은 확정 질문 6이 정함.
- 판단의 모든 분기에 이름이 있고, 모든 흐름에 끝이 있음.
- 다이어그램 점검: corthex-diagram `diagram-check.py`로 이 파일을 검사함(결과는 커밋 메시지와 worker_done에 적음).
