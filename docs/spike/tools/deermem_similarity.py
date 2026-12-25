"""Score sample pairs with the near-duplicate rule read from pinned DeerMem.

Re-implements the published rule (updater.py, ``_fact_content_tokens`` and
``_fact_content_similarity``) from reading; it neither imports nor runs
DeerFlow. Upstream default threshold: 0.7 on token-Jaccard, same category.
"""

import re

CJK = "\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002fa1f"
TOKEN = re.compile(rf"[a-zA-Z0-9_]+|[{CJK}]+(?:\s+[{CJK}]+)*")
THRESHOLD = 0.7
# (relation MIS needs to see, existing fact, new fact)
PAIRS = [
    (
        "相同（换说法）",
        "物镜工作距离太短会撞到样品池，选型前要核对工作距离",
        "选物镜时先确认工作距离，否则可能碰到样品池",
    ),
    (
        "相同（只改语气）",
        "激光器预热 30 分钟后再采集拉曼光谱",
        "激光器预热 30 分钟后才能采集拉曼光谱",
    ),
    (
        "矛盾（数值不同）",
        "采集拉曼光谱前，激光器至少需要预热 30 分钟才能稳定输出功率",
        "采集拉曼光谱前，激光器至少需要预热 5 分钟才能稳定输出功率",
    ),
    (
        "矛盾（否定）",
        "532 nm 激光器适合测量荧光背景强的生物样品",
        "532 nm 激光器不适合测量荧光背景强的生物样品",
    ),
    (
        "更具体（加了条件）",
        "光谱仪狭缝宽度用 50 um 可以兼顾分辨率和通光量",
        "光谱仪狭缝宽度用 50 um 可以兼顾分辨率和通光量，仅限 785 nm 光路",
    ),
]


def tokens(text):
    result = []
    for match in TOKEN.finditer(text.strip().lower()):
        run = match.group()
        if run[0].isascii():
            result.append(run)
        else:
            run = "".join(run.split())
            result += [run] if len(run) == 1 else [run[i : i + 2] for i in range(len(run) - 1)]
    return set(result[:128])


def similarity(left, right):
    a, b = tokens(left), tokens(right)
    return len(a & b) / len(a | b) if a and b else 0.0


if __name__ == "__main__":
    for relation, old, new in PAIRS:
        score = similarity(old, new)
        print(f"{relation}\t{score:.2f}\t{'merge' if score >= THRESHOLD else 'keep both'}")
