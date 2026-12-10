# SCENE-006 실제 서비스 녹화 검증

2026-12-10 17:02 KST 녹화 · PJ-018 · 서비스 albatross db64e3d(통합 기록 `web/QA-real.md`)

- [48초 영상](deck/media/demo.mp4) · [컷 지점](deck/media/demo-cues.json) · 합성 스크립트 [video/compose_demo_plain.py](video/compose_demo_plain.py)
- 1920×1080, 30fps, 1,440프레임, H.264 High, faststart, 무음(음성은 덱에서 따로 재생), 1,936,438바이트, sha256 1fd14848…dc21.
- **[화면 맞춤] 확대 없음(동희님 16:51 "시연 영상 확대 같은 거 하지 말고 그냥 하라고")**: 화면 그대로 녹화한 프레임만 쓴다. 확대·자르기(crop)·패닝은 하지 않았고, 편집은 대기 구간(파일 처리, 초안 생성, 색인, Agent 검색 중 화면)을 잘라 낸 것뿐이다. 앞 영상(16:14)에서 쓰던 확대 구간과 따로 그린 호출 기록 표는 뺐다.
- 녹화 방법: 기존 서비스와 live 볼륨은 그대로 두고, 같은 코드로 서버를 하나 더 띄워(127.0.0.1:18130, 새 Docker 볼륨) 빈 사례에서 `web/test/real_walk.py`를 처음부터 끝까지 한 번에 돌렸다(16:56~17:02 KST, 375.0초, 페이지 오류 0). 녹화하는 동안은 실험 리드에게 알려 시연 서비스 호출을 먼저 처리하게 했다. Qwen 3.7-plus와 AutoRAG Agent를 실제로 호출했고, 모의 응답은 쓰지 않았다.
- 컷 경계는 화면 전환 중 '불러오는 중' 프레임이 들어가지 않게 맞췄다(48초 전체 프레임 검사로 빈 화면 0개).

| 영상 시간 | 내용 | 실제 관측(real_walk.py events.json) |
|---|---|---|
| 0–7초 | A 업로드, 지원하지 않는 형식 1개 거절, 19개 처리 완료 | 수집 종료 후 파일 처리 완료까지 139.3초(19/19) |
| 7–16초 | 알파봇 초안: 장비 수량 5→6 최신 후보, 사양 후보, 보완 질문 | 초안 botStatus ok, 필수 항목 다 채움, 발주 번호 PJ-018-PO, 수량 6 |
| 16–21초 | A 제출 / C 승인 / B v1 | v1 승인 |
| 21–30초 | B '장비 수량은?' → 답 6과 근거(변경회의록), 호출 기록 카드 | status ok, Agent called=true/ok=true, 검색 결과 1건, Agent 16.46초, Qwen 3.7-plus 6.28초, 요청 744d57c1-e567-4189-a434-108f4df67a90 |
| 30–42초 | '유지보수 계약 체결 여부' 모름 → 문의 → C 답변 → v2에서 C 근거로 답 | v1 unknown(Agent 검색 도구 3회), v2 status ok·C 답변 근거 1건, 요청 d7a697e0-4220-4780-af1a-5434e1ea34a5 |
| 42–48초 | 승인본 v2, 워크플로우 패키지 7개 파일, 버전 관리 v1·v2 | ZIP 7개 파일(agent.md, role.md, reference.md, skill.md, 인수인계서.md, install.sh, install.ps1), CRC 정상 |

원본 녹화(webm)·스크린샷·ZIP·events.json은 로컬(/tmp/demo-rerec-walk)에만 둔다. 모름 답변에는 답변 근거를 붙이지 않았고, 검색 도구 0회는 Agent의 prefetch 결과다.
