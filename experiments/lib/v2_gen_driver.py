"""Readiness-based V2 standard RAG runner; resume only unmeasured IDs."""
import json
from pathlib import Path
import subprocess
import sys
import time
from v2_gen import ROOT, READY, CELLS, check_budget, read_jsonl, summarize, kst, now, lease_active, SLOTS

LIB=Path(__file__).parent
PYTHON=sys.executable
KIWI='/home/orca/work/qwen-kiwi-exp/.venv/bin/python'
PRIORITY=(1,6,2,3,4,5,14,15)
ACTIVE={}
FAILED={}
STOPFILE=ROOT/'GEN-stop'

def readiness(cell):
    deps=['chunks']
    for name in CELLS[cell]:
        if name.startswith('kg-'): deps.append(name)
        elif name!='rerank': deps.append('index-'+name)
    return all((READY/(name+'.done')).exists() for name in deps)

def counts(cell,phase,split):
    p=ROOT/str(cell)/(phase+'.jsonl')
    return sum(r['split']==split for r in read_jsonl(p)) if p.exists() else 0

def active_manual(cell):
    for child in Path('/proc').glob('[0-9]*/cmdline'):
        try: argv=child.read_bytes().split(b'\0')
        except OSError: continue
        for i,a in enumerate(argv):
            if a.endswith(b'/v2_gen.py') and argv[i+1:i+2]==[str(cell).encode()]:
                return True
    return False

def next_phase(cell):
    for split,n in [('dev',100),('test',200)]:
        for phase,file in [('retrieve','retrieval'),('generate','generated'),('judge','judged')]:
            if counts(cell,file,split)<n:
                if phase=='judge' and not (READY/'judge.done').exists(): return None
                return phase,split
    return 'summary','all'

def launch(cell,phase,split,workers):
    binary=KIWI if cell==6 and phase=='retrieve' else PYTHON
    folder=ROOT/str(cell); folder.mkdir(exist_ok=True)
    log=(folder/'run.log').open('a')
    argv=[binary,str(LIB/'v2_gen.py'),str(cell),phase,split,'--workers',str(workers)]
    proc=subprocess.Popen(argv,stdout=log,stderr=subprocess.STDOUT)
    log.close()
    ACTIVE[cell]=(proc,phase,split)
    print(kst(now()),'start',cell,phase,split,workers,flush=True)

def report(stopped=None):
    text=['# V2 일반 RAG 실험 결과','',
          '- 결정: 동희님 12/10 16:38 음성 “일단은 해”, 16:46 “그냥 계속해.”',
          '- 입력: 같은 파싱 문서 976개, 1,000자/150자 겹침 청크(1428개).',
          '- 설정: BM25 k1=1.5 b=.75, 후보 최대 50, RRF k=60, rerank 후보 25, 최종 근거 5개.',
          '- 생성 qwen3.7-plus, 채점 qwen3.8-max/JUDGE-v2.4 경량, temperature=0. 원문·청크는 채점에 미전송.',
          '- 이유까지 맞힘은 이유 평가 대상에서 값과 이유 모두 correct인 경우.',
          '- hit@5 분모는 정답 근거가 존재하는 문항. Wilson 95%, 같은 ID McNemar는 각 칸 summary.json.',
          '- 비용은 칸별 모델 사용량 정가 환산과 전체 호출자 report.py 추정치를 구분.',
          '', '| 칸 | 검색·답·채점 | hit@5 다 | hit@5 하나라도 | 값 | 이유까지 | USD(정가) | 경과 초 |',
          '|---|---|---:|---:|---:|---:|---:|---:|']
    def show(m):
        return f'{m["k"]}/{m["n"]} ({100*m["rate"]:.1f}%)' if m['n'] else '—'
    for cell in PRIORITY:
        p=ROOT/str(cell)/'summary.json'
        if not p.exists():
            text.append(f'| #{cell} | 준비 대기 | — | — | — | — | — | — |');continue
        s=json.loads(p.read_text()); m=s['metrics']['all']
        text.append(f'| #{cell} | {s["retrieved"]}/{s["generated"]}/{s["judged"]} | '
                    +' | '.join(show(m[k]) for k in ('hit_all','hit_any','value','value_and_reason'))
                    +f' | {s["estimated_usd_list"]:.4f} | {s.get("wall_seconds",0):.0f} |')
    try:
        usage=json.loads(subprocess.check_output(['python3','/home/orca/work/qwen-usage/report.py','--live-only','--json']))
        text+=['','## 호출자 비용','']
        for caller in ('exp:v2-gen','exp:V2-GEN-judge'):
            r=usage['by_caller'].get(caller,{})
            text.append(f'- {caller}: USD {r.get("estimated_usd","0")}, 입력 {r.get("input_tokens",0):,}, 출력 {r.get("output_tokens",0):,}, 사용량 미반환 {r.get("missing_usage_calls",0)}건.')
    except Exception as e: text.append(f'\n- 비용 보고서 실패: {type(e).__name__}')
    text+=['',f'### {kst(now())} · 일반 RAG 실험', '- 완료: 표의 실제 저장 문항 수.',
           '- 검증: 동결 SHA-256 및 청크/문항 ID 확인, 개별 칸 summary.json.',
           '- 진행 기록: 최초 Orca CLI 직접 댓글 권한 오류 후 코디네이터 지시에 따라 status로 전달.',
           '- 다음: '+(stopped or '미완료 칸은 준비 신호부터 실행; 완료 칸 재실행 없음.')]
    for cell,error in FAILED.items():text.append(f'- 칸 #{cell} 미완료: {error}; {ROOT/str(cell)/"run.log"}')
    (ROOT/'GEN-REPORT.md').write_text('\n'.join(text)+'\n')

def main():
    done=set(); failures={}
    last_ready=0.
    ready_cells=set()
    while len(done)<len(PRIORITY):
        if STOPFILE.exists(): raise RuntimeError('manual stop')
        check_budget()
        for cell,(proc,phase,split) in list(ACTIVE.items()):
            rc=proc.poll()
            if rc is None:continue
            del ACTIVE[cell]
            if rc:
                key=(cell,phase,split)
                failures[key]=failures.get(key,0)+1
                print(kst(now()),'phase failed',key,rc,'attempt',failures[key],flush=True)
                check_budget()
                if failures[key]>=2:
                    FAILED[cell]=f'{phase} {split} 2회 실패'
                    done.add(cell)
                    summarize(cell)
                    report()
            elif phase=='summary':
                done.add(cell);report()
        if time.monotonic()-last_ready>=30:
            ready_cells={c for c in PRIORITY if readiness(c)}
            last_ready=time.monotonic()
        for cell in PRIORITY:
            if cell in ACTIVE or cell in done or cell not in ready_cells or active_manual(cell): continue
            phase=next_phase(cell)
            if phase is None: continue
            if len(ACTIVE)>=2:break
            workers=4 if lease_active() else 8
            launch(cell,*phase,workers)
        if len(done)<len(PRIORITY):time.sleep(2 if ACTIVE else 30)
    for cell in PRIORITY:summarize(cell)
    if FAILED:
        report('일부 칸 미완료. 나머지 칸 결과 취합 및 README 반영은 코디네이터가 진행.')
        sys.exit(1)
    report('완료. 결과 취합 및 README 반영은 코디네이터가 진행.')

if __name__=='__main__':
    try:main()
    except Exception as e:
        print('GEN stopped:',str(e),flush=True)
        for proc,_,_ in ACTIVE.values():
            if proc.poll() is None: proc.terminate()
        for proc,_,_ in ACTIVE.values():
            proc.wait()
            # Only remove leases belonging to our now-exited child.
            for p in SLOTS.glob('[0-7]'):
                try:
                    if json.loads(p.read_text()).get('pid')==proc.pid:p.unlink()
                except (ValueError,OSError):pass
        for cell in PRIORITY:
            if (ROOT/str(cell)/'freeze.json').exists():
                try:summarize(cell)
                except Exception:pass
        report('중단: '+str(e))
        sys.exit(1)
