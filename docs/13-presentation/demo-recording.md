# SCENE-006 실제 서비스 녹화 검증

2026-12-10 16:14 KST · PJ-018 · 서비스 통합 기록 b7594c3 (`web/QA-real.md`).

- [48초 영상](deck/media/demo.mp4) · [컷 지점](deck/media/demo-cues.json)
- 1920×1080, 30fps, 1,440 frames, H.264 High, faststart, 무음(덱에서 별도 음성), 2,531,559 bytes. AX video_qa findings=[]; 실제 프레임 6컷 확인, 마지막 프레임 ZIP 패키지.
- Qwen 3.7-plus 및 AutoRAG Agent 2.16.4 실호출 기록을 화면에 담았다. 영상은 수집/초안/v1/v2까지 동일 사례의 실제 Chromium 녹화이며 대기 구간을 삭제했고 일부 화면을 확대했다. 개발 중 실패한 AI 응답이나 mock은 사용하지 않았다.

| 영상 시간 | 내용 | 실제 관측 |
|---|---|---|
| 0–7초 | A 업로드, 19개 자료 처리 완료 | 수집 종료부터 파일 완료 132.93초, 지원 불가 형식 1개 거절 |
| 7–16초 | 알파봇 후보/질문, 5→6 A 확인, 실제 Qwen 호출 기록 | 초안 성공 재시도 97.697초; 요청 ID a0d1ddd3-e6b3-48d1-a88b-8e64105f51c3, 호출 기록은 ai_calls에서 해당 ID로 읽은 모델·토큰·시간 |
| 16–21초 | A 제출 / C 승인 / B v1 | v1 색인 9.918초 |
| 21–30초 | B 장비 수량 질문·답 6·Agent trace 확대 | 39.122초; Agent called=true/ok=true, prefetch 1건, 검색 도구 0회; Qwen 4.123초. 697a3730-dede-4004-8103-dcad14b90c48 |
| 30–42초 | 유지보수 모름 → 문의 등록 → C 답변 → v2 근거 | v1 unknown 40.303초, Agent 검색 도구 3회; v2 색인 12.251초; v2 동일 질문 23.16초, C 근거 1건. 424f4dbb-38ec-49fa-9d9a-fd7a0bbf16c6 |
| 42–48초 | v2 승인본 / ZIP 받기 | 실제 다운로드 ZIP CRC 정상, 7개 파일 |

초기 화면에서 trace의 '근거 N건' 표기는 검색 결과 건수였고 최종 서비스에서는 '검색 결과 N건'으로 수정했다. 모름 답변에 답변 근거를 부여하지 않았다. 검색 도구 0회는 실제 Agent 호출의 prefetch 결과이며 호출 회수를 부풀리지 않았다. 알파봇 timeout, beta JSON mode 오류, 근거 wrapper, relay 종료를 고친 뒤 실제 성공 화면만 편집했다.
