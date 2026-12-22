"""Quick visual triage. Paths are relative to the working directory."""
import sys
from itertools import combinations
from pathlib import Path
from core import MAX_COUNT, main, need
from pixels import sample, compare


def run(args):
    need(2 <= len(args) <= MAX_COUNT + 1, "用法 python -B scripts/review.py 原图.webp 成图1.png [成图2.png ...]")
    items=[sample(Path.cwd(),s) for s in args]
    pairs=[dict(pair=[i,j],**compare(items[i],items[j])) for i,j in combinations(range(len(items)),2)]
    return dict(status="review_pending",index_base=0,sizes=[p[0] for p in items],pairs=pairs,
                note="编号 0 为原图。不同宽高比不比较缩略图色差。重复与边缘相似仅供复核。")


if __name__=="__main__":
    sys.exit(main(run))
