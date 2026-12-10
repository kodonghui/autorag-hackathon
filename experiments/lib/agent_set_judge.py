"""Use the shared JUDGE-v1 unchanged for dev/test Agent outputs, with global budget stop."""
import argparse
from pathlib import Path
import sys
import math
import g_rag_common as common
import judge
import kiwi_judge  # parent R4-K tag on the R4-X control only

parser = argparse.ArgumentParser(add_help=False)
parser.add_argument('--golden', required=True, type=Path)
args, rest = parser.parse_known_args()
judge.GOLDEN = args.golden
common.TOKEN_LIMIT = math.inf  # owner 15:08: one shared USD guard, not per-arm token caps
original_reserve = common.Qwen._reserve
def reserve(self, tokens):
    if (common.ROOT/'agent-budget-stop.json').exists():
        raise common.SafeAPIError('shared USD budget stop')
    return original_reserve(self, tokens)
common.Qwen._reserve = reserve
sys.argv = [sys.argv[0], *rest]
judge.main()
