"""Task-scoped local witness for provider quota/payment exhaustion.

Normal 429/rate-limit errors do not trigger the shared stop. Only explicit
provider quota/credit/balance/payment exhaustion (or HTTP 402) does. No raw
response text or credential is printed or stored by this watcher.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import time

ROOT=Path('/home/orca/work/qwen-exp')
STOP=ROOT/'agent-budget-stop.json'
PAID=re.compile(r'insufficient[_ .-]?(?:balance|credit|funds|quota)|payment[_ .-]?required|arrearage|overdue[_ .-]?(?:payment|account)|(?:balance|credit|funds)[_ .-]?(?:exhausted|insufficient)|(?:out of|no remaining) (?:credit|balance|funds)|(?:free|monthly|total|account)[_ .-]?(?:token[_ .-]?)?quota[_ .-]?(?:exceeded|exhausted)|quota[_ .-]?(?:exhausted|depleted)|(?:欠费|余额不足|额度已用尽|配额已耗尽|잔액 부족|결제 필요)',re.I)


def quota_reason(status, body):
    if status==402:return 'HTTP_402_PAYMENT_REQUIRED'
    if not isinstance(status,int) or status<400:return None
    if PAID.search(str(body or '')):return 'PROVIDER_QUOTA_OR_PAYMENT_EXHAUSTED'
    return None


def stop(arm,status,reason):
    record={'reason':reason,'http_status':status,'arm':arm,'time_kst':dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat()}
    try:
        fd=os.open(STOP,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    except FileExistsError:return
    with os.fdopen(fd,'w') as f:json.dump(record,f)
    print(json.dumps(record),flush=True)


def main():
    p=argparse.ArgumentParser();p.add_argument('--since',type=float,required=True);p.add_argument('--interval',type=float,default=5);a=p.parse_args()
    seen=set()
    while not STOP.exists():
        for arm in ('R1','R2'):
            for file in (ROOT/'cache'/arm).glob('*.json'):
                try:
                    st=file.stat(); token=(file,st.st_mtime_ns)
                    if st.st_mtime<a.since or token in seen:continue
                    seen.add(token)
                    o=json.loads(file.read_text());status=o.get('status',o.get('http'))
                    reason=quota_reason(status,o.get('body',o.get('text')))
                    if reason:stop(arm,status,reason);return
                except (OSError,ValueError,TypeError):continue
            for file in (ROOT/'results'/'ALL300'/arm/'embedding-calls.jsonl',ROOT/'results'/'ALL300'/arm/'qwen-calls.jsonl'):
                if not file.exists():continue
                try:
                    for line in file.read_text().splitlines():
                        o=json.loads(line); status=o.get('http');stamp=o.get('time',o.get('started',0)/1000)
                        if stamp>=a.since and status==402:
                            stop(arm,status,'HTTP_402_PAYMENT_REQUIRED');return
                except (OSError,ValueError,TypeError):pass
        time.sleep(a.interval)
    print('Shared provider stop file present; no new questions.',flush=True)


if __name__=='__main__':main()
