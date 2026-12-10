# 300문항 확대 평가 설정 동결
동결: 2026-12-10 15:03 KST (test 결과 조회 전). 표본: golden-dev 100, golden-test 200. 기존 S30/F100 결과는 변경하지 않는다.

- A/R0-lite: 기존 원본 1,062파일 색인, Lite.retrieve topK=5; topK=50 후보 별도. dev 기존 결과 재사용.
- G1: 기존 G1 index, text-embedding-v4, 1024차원, emb-v1 (기존 role 기본값 유지), cosine top-5 청크; 기존 dev 결과 재사용. test 질의 벡터 미캐시이면 Phase 2에서 임베딩 호출 후 실행 (Phase 1 Qwen 0 원칙).
- G2: 기존 chunks.jsonl, 1000자/200 overlap, Okapi k1=1.5 b=.75, 동일 단어+한국어 2-gram, top-5 청크.
- G2-K: G2와 동일 청크/BM25, Kiwi 0.25.1 cong 모든 형태소 소문자, 줄 단위.
- R4-X/K: 기존 KX-B/KK-B, BM25 only; original/Kiwi cong 질문, topK=5 청크.
- R1 retrieval: R1 기존 dense+sparse+BM25 index, topK=5, dense 질의 임베딩 필요 시 Phase 2에서 호출. 로컬 검색 실행 불가 시 미완.
- G1/G2/G2-K 생성·채점: 위 top-5 청크, 기존 GEN-v1/JUDGE-v1, qwen3.7-plus/qwen3.8-max temp 0 thinking off. dev 기존 측정 결과 그대로, test 한번.
- R5: DESIGN의 R1 dense+sparse+BM25 index + R2-in adapter 리랭크(qwen3-rerank topN=25) + Agent topK=25 → R3 고정 KT snapshot RRF k=60 → top5, 원본 파싱 전문으로 GEN-v1, 기존 JUDGE-v1. Agent 자체 답도 따로 채점. R1/R2 adapter 사용 가능 여부는 test를 보기 전 연결 확인만, 실패 시 미완.
- R0-X/K: 동일 976 미러 문서 KX-SB/KK-SB, sparse KURE+BM25, 원문/Kiwi 질문, retrieval topK=5; Agent topK=5 동일 설정. 비용 제한에 따라 미완 허용.
- 지표: evidence 있는 질문 기준 hit_all/hit_any, 전체 질문 correct/n, partial 별도. Wilson 95%, paired exact two-sided McNemar (동일 ID, 동일 metric 적용 범위). A/R0-lite 기준 검색 및 G2 기준 정확도, R4-X/R0-X와 해당 Kiwi 대조 추가. 미완 표본은 실제 n과 공통 paired n 명시, 오류 별도.

## 운영 변경 기록(검색·생성 설정 유지)
- 15:08 이후 Agent 동시 실행 8→16→32, 429/timeout에서 아래 단계, 문항 오류 재시도 1회. `7170dd2`; 캐시 URL과 전송 URL 분리 `558fc56`. 테스트 질문의 검색/생성 설정은 바꾸지 않았습니다.
- 15:19 동희님 비용 상한 폐지. 할당/결제/키 오류만 공용 sentinel 중지(일반 HTTP429는 감속). 16:30은 집계 스냅샷이며 평가 계속. `d3fb9a7`.
- 15:16 LangSmith 월간 trace 한도 초과, 신규 전송 중지 `4428c44`. 실제 Qwen 응답 사용량 및 모델/시간은 report.py 기반, 본문 없는 로컬 기록.
- 15:19 freeze 신호(코디네이터 승인): dev100 완료 칸은 test200 시작, 미완 칸은 dev 완료 후 동일 설정. R0-X/K는 sparse 색인 완료 후 동일 설정; CPU 경쟁에 따른 일정 미완은 n 명시. R3-tool은 코디네이터와 합의된 S30 연결 확인만 유지.
- G1 test 질의 벡터 0/200 캐시로 Phase 1에는 모델 호출하지 않았으며 Phase 2에서 200 질의 임베딩만 생성했습니다. Kiwi venv Python 3.11은 math.sumprod 미지원으로 벡터 캐시 생성 직후(검색 결과를 쓰기 전) 종료했으므로 동일 cosine 구현을 시스템 Python 3.12에서 최초 test 순위 측정했습니다.
- R5/R1의 MinSync 로컬 relay 주소는 전송 위치만 변경(동일 text-embedding-v4 모델·cache key). R5 dev 이후 test 설정 해시는 `/home/orca/work/qwen-exp/results/ALL300/R5/test-freeze.sha256`에 기록.
- qwen4-max 단계는 동희님 15:16/15:19 지시에 따른 별도 사후 평가. 1단계에서 완료된 300문항 답 정확도 기준 최고 조합을 선택하고, 동률이면 test 정확도→hit_all 순으로 비교합니다. 같은 test 재사용이므로 새로운 독립 일반화 증거가 아닙니다. GEN-v1 원본 캐시 해시 및 답변 일치 확인 후 최종 생성 모델만 교체.
- 15:58 코디네이터 승인(msg_1edb143a1f33): 2단계는 16:00 기준 완료된 칸 중 최고였던 R3로 실행. R0-X/K는 색인/300문항 계속하며 이후 더 높아도 결과에 그대로 표시하고 qwen4-max는 R3 한 번만 진행. R3 207/300(69.0%), test 138/200(69.0%); R5 완료 후 199/300(66.3%), test 136/200(68.0%). 선택 근거 `ALL300/R3-Q4/selection.json`.
