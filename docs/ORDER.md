# 단계 순서 (이 저장소)

> 상태: 초안(체크포인트 전)

동희님 결정(2026-12-10 13:25): "이 코르텍스를 살짝 변형해서 하자". CORTHEX 기본 순서를 이 저장소에서만 아래처럼 바꿔 씀. 폴더 이름은 오늘 바꾸지 않음.

## 새 단계 번호 ↔ 기존 폴더

| 새 단계 | 내용 | ID | 파일(기존 폴더) |
| --- | --- | --- | --- |
| 00 | 시작 대화 요약 | - | `docs/00-conversation/summary.md` |
| 01 | 서비스 기획서 + 요구사항 | REQ | `docs/02-prd/brief.md`, `docs/02-prd/requirements.md` |
| 02 | 정책 정의서 | POL | `docs/02-prd/policies.md` |
| 03 | DDD(도메인) | CTX, TERM | `docs/01-domain/domain.md` |
| 04 | 사용자 흐름 | FL | `docs/03-user-flow/flows.md` |
| 05 | 와이어프레임(사이트맵 + 화면별 저해상도 골격: 배치·입력·버튼·표시 필드) | SCR | `docs/05-wireframe/` (새 폴더 예정) |
| 06 | ERD | TBL | `docs/05-erd/erd.md` |
| 07 | API(06·05 입력, 요청·응답 예시, 오류 코드) | API | `docs/06-api/api.md` |
| 08 | 통합 기능 명세(행마다 REQ·POL·FL·SCR·TBL·API 연결, 요청·응답·예외·수용 기준, 분기점) | SPEC | `docs/04-functional-spec/spec.md` |
| 09 | WBS(백엔드·프론트 트랙, 만나는 지점 = API 계약·mock 응답) | TASK | `docs/10-wbs/wbs.md` |
| 10 | 개발(병렬, 프론트는 08 응답 예시로 mock) | - | 코드 |
| 11 | 통합·QA | TC, BUG | `docs/12-qa/` (예정) |
| 12 | 발표·영상 | SCENE | `docs/13-presentation/` (예정) |

- 지금 있는 01~10 폴더의 문서는 새 단계의 참고 초안임. 각 새 단계는 이 초안에서 출발하고, 체크포인트를 통과해야 확정됨.
- `docs/01-domain/domain.md`(a8b075d)는 새 03의 초안임. 새 01·02 체크포인트 뒤에 03 체크포인트를 올림.

## 규칙

- 단계마다 체크포인트를 통과한 뒤 다음 단계로 감. 체크포인트는 동희님이 답함.
- 분기(09 WBS에서 두 트랙으로 나뉜 뒤)에 API를 바꾸려면 08 통합 기능 명세부터 고치고 두 트랙에 알림.
