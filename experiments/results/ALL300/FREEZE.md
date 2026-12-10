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
