# 사용량 기록 장치 변경
- 실제 실행 소스 디렉터리: `/home/orca/work/qwen-usage` (Git 저장소 아님). 이 저장소는 변경 패치와 검증 증거를 관리합니다.
- `proxy.py`: 환경 변수 QWEN_UPSTREAM_HOST, 기본 기존 Model Studio hostname 유지, Alibaba Cloud hostname만 허용. 서비스의 X-Request-Trace-Id 헤더가 있을 때 trace_id로 그대로 기록하고 upstream에는 전달하지 않습니다. 본문·인증 헤더 미기록.
- `audit.py`: ALL300/arm 중첩 원장과 arm cache의 논리 arm 키 일치. report.py 자체 미변경.
- 15:23:00 보정 전 $27.12902832(16,786 호출, 공용 ALL300 $15.11872821) → 15:23:47 보정 후 $12.37933146(11,197 호출). 동시 실행으로 시각이 다르므로 정확한 동일시점 차액이 아닌 스냅샷 비교.
- 프록시 기존 프로세스 재시작하지 않음. 다음 재시작에서 새 호스트 및 trace_id 변경 적용. 키 교체 절차 README.md 5단계.
- 테스트: `cd /home/orca/work/qwen-usage && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_proxy test_report` 10개 모두 통과(실제 과금 호출 없음). 실제 원본 로그 `/home/orca/work/qwen-exp/results/ALL300/usage-tools.tests.log`.
- 적용된 파일 SHA-256:
81b44ab675f4cc0b5cf4c510f896da3150e013af1dec727cea7f25d1d2184e45  proxy.py
b69c7ae9f125547e53c6859cd2c54b0aca4bdfa22d30e5eab1f0ab5f5fc84dc2  audit.py
624f44ea12981cc519e0e9a87ec05c5e3e7e5f451a79fb808cc73815a4d0382f  README.md
ef6369c8f5b0cb2de86fda4245763757125ffdefbad82120bedd67d3a515f648  test_proxy.py
5928325567698b9bc41c6c2c85a9e23de889984fd0aa9ec27015241d91c39443  test_report.py
