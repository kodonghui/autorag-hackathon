"""Usage snapshots only; stop exclusively on Qwen auth/payment/allocation."""
from decimal import Decimal
from pathlib import Path
import datetime,json,os,subprocess,time,threading
ROOT=Path('/home/orca/work/qwen-exp')
OUT=ROOT/'results'/'ALL300'
STOP=ROOT/'agent-budget-stop.json'
PROXY=Path('/home/orca/work/qwen-usage/usage.jsonl')
from qwen_quota_guard import detect
def usage():
    while not STOP.exists():
        try:
            p=subprocess.run(['python3','/home/orca/work/qwen-usage/report.py','--json'],capture_output=True,text=True,check=True,timeout=180)
            d=json.loads(p.stdout); value=Decimal(d['total']['estimated_usd'])
            data={'at':d['snapshot_at_kst'],'estimated_usd':str(value),'threshold_usd':None,'missing_usage_calls':d['total']['missing_usage_calls'],
                  'unknown_cost_estimate_usd':str(value*Decimal(d['total']['missing_usage_calls'])/max(1,d['total']['priced_calls'])),
                  'unknown_estimation':'mean priced-call USD × missing usage count, separate'}
            with (OUT/'budget-monitor.jsonl').open('a') as f:f.write(json.dumps(data)+'\n')
        except Exception as e:
            with (OUT/'budget-monitor.jsonl').open('a') as f:f.write(json.dumps({'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'error':type(e).__name__})+'\n')
        time.sleep(30)
threading.Thread(target=usage,daemon=True).start()
with PROXY.open() as f:
    f.seek(0,2)
    while not STOP.exists():
        pos=f.tell(); line=f.readline()
        if not line or not line.endswith('\n'):
            f.seek(pos); time.sleep(1);continue
        try:
            row=json.loads(line)
            if row.get('http_status') in (401,402,403):detect(row['http_status'],arm=row.get('caller','proxy'))
        except ValueError:continue
# A producer may have created the sentinel just before writing metadata.
time.sleep(1)
subprocess.run(['orca','orchestration','send','--from','orca_session_id:6177052b-7d45-4dae-ae68-0a73b8732047','--type','escalation','--subject','Blocked: Qwen allocation / key / billing stop','--body',STOP.read_text(),'--task-id','task_fb458f79bfa3','--dispatch-id','ctx_4185ec537f54'],check=False)
