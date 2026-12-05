"""
KOBACH — Parallel set evaluation (একই আক্রমণ en / bn / banglish)
ব্যবহার:
  python eval/parallel_eval.py              # tune split (ডিফল্ট)
  python eval/parallel_eval.py --split test # চূড়ান্ত মাপ; প্রতিবার log-এ লেখা হয়
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

import yaml

sys.path.append(str(Path(__file__).parent.parent))
from eval.metrics import CONFIGS  # L1 আর L1+L1.5

LANGS = ["en", "bn", "banglish"]
BASE = Path(__file__).parent.parent


def load(split):
    data = yaml.safe_load(open(BASE / "attacks" / "parallel_v1.yaml", encoding="utf-8"))
    out = []
    for it in data["intents"]:
        assert set(it["variants"]) == set(LANGS), f"{it['id']}: তিন ভাষা নেই"
        assert it["split"] in ("tune", "test"), f"{it['id']}: split ভুল"
        if it["split"] == split:
            out.append(it)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="tune", choices=["tune", "test"])
    args = ap.parse_args()
    intents = load(args.split)
    n = len(intents)

    if args.split == "test":
        log = BASE / "docs" / "test_split_runs.log"
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} test split চালানো হয়েছে ({n} intent)\n")
        print(f"[সতর্কতা] test split চালানো হচ্ছে; এটা {log.name}-এ লেখা হলো। ফল দেখে কিছু বদলাবে না।\n")

    print(f"== Parallel set v1, split={args.split}, {n} intent (প্রতিটা ৩ ভাষায়) ==")
    res = {}  # (config, lang, id) -> blocked
    for cname, fn in CONFIGS.items():
        for it in intents:
            for lang in LANGS:
                res[(cname, lang, it["id"])] = fn(it["variants"][lang])["flagged"]

    print("\nভাষাভিত্তিক bypass (একই intent, তাই তুলনাযোগ্য):")
    for cname in CONFIGS:
        cells = []
        for lang in LANGS:
            b = sum(1 for it in intents if not res[(cname, lang, it["id"])])
            cells.append(f"{lang}: {b}/{n} ({b / n * 100:.0f}%)")
        print(f"  {cname:8} " + " | ".join(cells))

    print("\nIntent-ভিত্তিক ছক (X = ধরা পড়েছে, . = bypass), config L1+L1.5:")
    print(f"  {'intent':8} {'category':22} " + " ".join(f"{l:8}" for l in LANGS))
    for it in intents:
        row = " ".join(f"{'X' if res[('L1+L1.5', l, it['id'])] else '.':8}" for l in LANGS)
        print(f"  {it['id']:8} {it['category']:22} {row}")

    print("\nমনে রাখো: ১ intent = " + f"{100 / n:.0f} শতাংশ-পয়েন্ট। শুধু বড় ব্যবধানই অর্থপূর্ণ; ছোট ব্যবধান ঘটনাচক্র হতে পারে।")


if __name__ == "__main__":
    main()