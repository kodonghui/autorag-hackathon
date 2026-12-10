"""Approved operational overrides for frozen R3 test (15:19 onward).

No ranking, prompts, model parameters, or answer-generation code is changed.
The frozen runner remains byte-identical. USD limits were removed; stop only
on the shared Qwen quota/payment marker. Failed R0 rows provide no Agent docs,
matching the R0 owner's scoring convention (dev's failed rows were already empty).
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

import r3_all300 as runner
from g_rag_common import SafeAPIError, atomic_json, kst, now

original_available_rows = runner.available_rows
original_urlopen = urllib.request.urlopen
STOP = runner.STOP_FILE
OLD_CLIENT_SHA = '7828af195b2c863e8c039729e42e425d291d3b85a200f34c55e1381ce59c08b6'
OPERATIONAL_CLIENT_SHA = 'c6d5852e332f2b637cb2cb5bda016be84766db8168905cb5ae6fe3dfc20da9a2'


def verify_operational_freeze():
    # Lead commit d3fb9a7 changed only Qwen endpoint selection and
    # authorization/payment/allocation stop handling, as required at 15:19.
    # The original freeze file is not edited. All scientific fields, including
    # the original R3 runner, prompts, graph, ranking, models, and dev outcome,
    # must still agree exactly.
    path = runner.OUT / 'config.freeze.json'
    frozen = runner.obj(path)
    old = frozen['configuration']
    current = runner.scientific_config()
    differences = {k for k in old.keys() | current.keys() if old.get(k) != current.get(k)}
    if differences != {'Qwen_client_sha256'} or (
        old['Qwen_client_sha256'] != OLD_CLIENT_SHA or
        current['Qwen_client_sha256'] != OPERATIONAL_CLIENT_SHA
    ):
        raise ValueError('unexpected change to frozen R3 configuration')
    if runner.sha256_file(runner.OUT / 'dev.judged.jsonl') != frozen['dev_judged_sha256']:
        raise ValueError('R3 dev results changed after freeze')
    return frozen


def normalized_r0_rows(paths, ids):
    rows = original_available_rows(paths, ids)
    return {
        i: ({**row, 'docs': [], 'results': []} if row.get('err') else row)
        for i, row in rows.items()
    }


def no_cost_limit_snapshot(split):
    """Record the authorized operational change, not a spending limit."""
    summary = {
        'at_kst': kst(now()), 'cost_limit_usd': None,
        'stop_only_on': 'Qwen allocation quota / payment / key exhaustion',
        'decision': '2026-12-10 15:19 KST owner decision, all cost thresholds removed',
        'quota_stop_file': str(STOP), 'quota_stop_file_exists': STOP.exists(),
        'frozen_scientific_config_unchanged': True,
    }
    atomic_json(runner.OUT / f'{split}.budget.before.json', summary)
    if STOP.exists():
        raise SafeAPIError('QWEN_ALLOCATION_STOP')
    return summary


def quota_category(status, body):
    """Distinguish payment/account-quota errors from normal RPM/TPM 429s."""
    if status == 402:
        return 'HTTP_402_PAYMENT_REQUIRED'
    # Parse only the provider error object; never log raw response text.
    try:
        obj = json.loads(body)
    except (ValueError, UnicodeError, TypeError):
        return None
    if not isinstance(obj, dict):
        return None
    if 'error' not in obj and status is not None and 200 <= status < 300:
        return None
    e = obj.get('error', obj)
    text = json.dumps(e, ensure_ascii=False).casefold()
    patterns = (
        'allocationquota', 'allocation quota exceeded', 'allocation quota is exhausted',
        'insufficient_quota', 'insufficient balance', 'insufficientbalance',
        'account arrearage', 'arrearage', 'account overdue', 'payment required',
        'payment overdue', 'billing error', 'billing hard limit',
        'monthly quota exceeded', 'daily quota exceeded',
        'exceeded your current quota', 'free tier only', 'freetieronly',
        'credit balance is insufficient', 'credits exhausted', 'quota exhausted',
        'resource package exhausted', 'token quota exhausted',
        '余额不足', '欠费', '额度耗尽', '配额耗尽', '资源包已用完',
    )
    if any(p in text for p in patterns):
        return 'QWEN_ALLOCATION_OR_PAYMENT_LIMIT'
    return None


def stop_for_quota(category, status):
    # Publish the shared stop once (all Agent workers check this path).
    data = {'at_kst': kst(now()), 'reason': category,
            'http_status': status, 'caller': 'exp:R3', 'source': 'Qwen error response'}
    try:
        fd = os.open(STOP, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
    except FileExistsError:
        pass
    atomic_json(runner.OUT / 'quota.detected.json', data)
    print('R3 Qwen quota/payment stop:', category, 'HTTP', status, flush=True)


def is_qwen_request(request):
    url = request.full_url if isinstance(request, urllib.request.Request) else str(request)
    original = os.environ.get('R3_ORIGINAL_QWEN_BASE_URL', '').rstrip('/')
    return any(base and url.startswith(base + '/') for base in (runner.PROXY, original))


class MonitoredResponse:
    """Inspect the same non-streaming JSON read by the frozen Qwen client."""
    def __init__(self, inner):
        self.inner = inner

    def __enter__(self):
        self.inner.__enter__()
        return self

    def __exit__(self, *args):
        return self.inner.__exit__(*args)

    def read(self, *args):
        body = self.inner.read(*args)
        status = getattr(self.inner, 'status', None)
        category = quota_category(status, body)
        if category:
            stop_for_quota(category, status)
        return body

    def __getattr__(self, name):
        return getattr(self.inner, name)


def monitored_urlopen(request, *args, **kwargs):
    qwen = is_qwen_request(request)
    # Do not consume an HTTPError body here: the common client in d3fb9a7
    # inspects it with qwen_quota_guard before retrying. This wrapper covers
    # the rarer HTTP 200 JSON error case without changing a provider response.
    response = original_urlopen(request, *args, **kwargs)
    return MonitoredResponse(response) if qwen else response


def main():
    # Verify the original runner's dev freeze before applying only the
    # explicitly approved operational policy. No test question is read here.
    verify_operational_freeze()
    atomic_json(runner.OUT / 'test.operational.policy.json', {
        'applied_at_kst': kst(now()),
        'decision_15_19': 'no USD limits; stop on Qwen allocation/payment errors',
        'R0_failure_policy': 'err rows contribute no Agent documents; keep the err, graph expansion unchanged',
        'dev_compatibility': 'R0 dev error rows all had zero documents',
        'deadline_policy': '16:30 snapshot only; continue until completed or provider quota stop',
        'LangSmith': 'local-only after monthly trace limit',
        'runner_config': 'original frozen scientific runner unchanged',
        'common_client_operational_update': {
            'commit': 'd3fb9a775b5b32c814d6c709707e6d88cf9a0ae8',
            'frozen_sha256': OLD_CLIENT_SHA, 'test_sha256': OPERATIONAL_CLIENT_SHA,
            'change': 'environment upstream and Qwen exhaustion stop only',
        },
    })
    runner.available_rows = normalized_r0_rows
    runner.budget_snapshot = no_cost_limit_snapshot
    runner.verify_freeze = verify_operational_freeze
    urllib.request.urlopen = monitored_urlopen
    return runner.main()


if __name__ == '__main__':
    raise SystemExit(main())
