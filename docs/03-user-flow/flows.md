# 사용자 흐름 (오늘 범위)

> 상태: 초안(체크포인트 전)

상태: 초안(2026-12-10). 체크포인트 대기. 근거: [도메인](../01-domain/domain.md) 4절 이벤트 흐름, [요구사항](../02-prd/requirements.md).

## FL-01 인수인계 한 바퀴: A → C → B

- 시작: 인수인계 건 한 건이 열려 있고, 화면 위 역할 전환으로 A·C·B를 바꿔 가며 진행.
- 끝: B가 같은 질문을 다시 해서 v2 승인본 기준 새 답을 받음.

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
| 분홍 이중 테두리 | Qwen·AutoRAG Agent가 하는 단계 |
| 보라 마름모 | 판단 |
| 초록 원통 | 승인본 저장 |
| 노랑 문서 | 앱 안 알림 |
| 파랑 둥근 상자 | 끝 |
| 주황 굵은 선 / 파랑 굵은 선 / 회색 선 | 승인본에 쓰기 / 승인본 읽기 / 그 밖의 이동 |

## 예외 경로

| ID | 상황 | 처리 |
| --- | --- | --- |
| FL-01-E1 | 읽히지 않는 형식(jpg·png·html) 업로드 | 받지 않고 '지원하지 않는 형식' 안내 |
| FL-01-E2 | 필수 항목이 비어 있는데 승인 요청 | 거절하고 빈 항목 표시 |
| FL-01-E3 | 승인 대기 중 A가 수정 시도 | 잠금 안내, 수정 안 됨 |
| FL-01-E4 | Qwen·AutoRAG Agent 시간 초과·오류 | 재시도 1회 후 '실패' 표시. '모름'과 다르게 보여 줌 |
| FL-01-E5 | 역할이 맞지 않는 동작(예: B가 승인) | 서버가 거절(403) |
| FL-01-E6 | 반려 사유 없이 반려 | 거절 |
| FL-01-E7 | 업무와 무관한 질문 | '이 인수인계 업무에 대한 질문만 답할 수 있어요' 안내, 문의 권하지 않음 |
| FL-01-E8 | 승인 전 B의 열람·질문·내려받기 | 서버가 거절(403), 화면은 '아직 승인된 인수인계서가 없음' |
| FL-01-E9 | 자료 수집을 끝낸 뒤 업로드 | 거절 |
| FL-01-E10 | 패키지 생성 실패 | 승인은 유지, 패키지는 '실패'와 다시 하기 |
