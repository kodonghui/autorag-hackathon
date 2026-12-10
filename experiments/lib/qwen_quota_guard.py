"""Stop new benchmark work on Qwen authorization/payment/allocation exhaustion."""
import datetime,json,os,re
from pathlib import Path
STOP=Path('/home/orca/work/qwen-exp/agent-budget-stop.json')
PATTERN=re.compile(r'arrearage|insufficient[ _.-]?(?:balance|quota|credit)|payment[ _.-]?required|billing[ _.-]?(?:error|disabled|limit)|credit.{0,30}exhaust|free[ _.-]?tier.{0,30}(?:only|exhaust)|quota.{0,30}(?:exhaust|insufficient)|allocationquota',re.I)
def detect(status,error_payload=b'',arm='unknown'):
    # Never store provider contents or headers. 429 rate throttling is not
    # exhaustion unless provider explicitly reports an allocation/payment code.
    if status not in (401,402,403) and not PATTERN.search(error_payload.decode('utf-8','replace') if isinstance(error_payload,bytes) else str(error_payload)):
        return False
    data={'reason':'Qwen auth/payment/allocation failure','http':status,'arm':arm,'at':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    try:
        fd=os.open(STOP,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as f: json.dump(data,f)
    except FileExistsError:pass
    return True
