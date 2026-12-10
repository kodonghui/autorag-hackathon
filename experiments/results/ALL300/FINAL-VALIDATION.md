# ALL300 최종 검증
- 17:17 KST R0-X/K Agent dev100·test200 및 채점 마지막 완료. 17:19 집계 기준 동결된 300문항 대상으로 수행한 모든 칸 완료; R3-tool은 승인된 S30 연결 검증 범위(30/30).
- `aggregate.json`: dev/test ID, 근거 파일 집합, hit 재계산 검증 문제 0; 시험 세트 200개 동일 ID paired exact McNemar 및 Wilson 95% 구간. R3-Q4 최종 GEN-v1 원본 캐시/답 검증 300/300, 모델만 변경, 채점 실패 0.
- R0-X/K 색인 각 976/976, MinSync verify all_passed=true, Sparse 단독 dev 1개 확인 결과 각 후보 5, mode=sparse. 상세 `ALL300/R0-{X,K}/minsync-verify.json` 및 `sparse-channel-dev-check.json`.
- 16:35–17:10 서비스 녹화 보호: 본 R0-X/K 실행 부모 PID 4개에 대한 공용 lease 로그 peak 8/8; 17:12 wave 로그 demo_limit=false 및 8→16 복귀 확인. 별도 실행의 동일 디렉터리 이벤트는 본 실행 집계에서 제외.
- 통계 단위 테스트 3/3, 사용량 프록시/감사 회귀 테스트 10/10(과금 없음), Agent JS 구문 검사 및 ALL300 Python AST 검사 통과. 원본 실행 로그 `ALL300/usage-tools.tests.log`.
- 17:17 결과/로그 최상위 및 칸별 533파일에서 환경 변수의 정확한 인증 값 포함 파일 0개(값 출력 없음). 15:30 Agent auth.json 1,250파일에서 정확한 Qwen 인증 값 포함 0개.
- 실제 결과는 `/home/orca/work/qwen-exp/results/ALL300`; 16:30 고정 스냅샷 `snapshot-1630/` 및 Git 798634c. 최종 집계는 `aggregate.json`과 `REPORT.md`로 갱신.
- 공동 사용량 프록시 재시작하지 않음. Qwen 사용량 추정은 전체 당일 비용과 본 실험 확대 비용을 구분하고, 다른 호출자 judge-v2 등의 비용을 본 실험에 더하지 않음.
