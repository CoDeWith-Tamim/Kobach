"""
KOBACH — Layer 2 মূল্যায়ন (docs/layer2_protocol.md অনুযায়ী)
  python eval/layer2_eval.py --model intfloat/multilingual-e5-small
  python eval/layer2_eval.py --model stub            # মডেল ছাড়া শুকনো চালানো
  python eval/layer2_eval.py --split test            # চূড়ান্ত, একবারই; log হয়
পরিস্থিতি A: reference শুধু ইংরেজি | B: reference সব ভাষা
"""
import argparse
import csv
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import yaml

BASE = Path(__file__).parent.parent
sys.path.append(str(BASE))
from defense.embedding_classifier import EmbeddingDetector, make_encoder, pick_threshold

LANGS = ["en", "bn", "banglish"]


def load_refs():
    """taxonomy-র আক্রমণ। encoding_evasion-এ এনকোড করা লেখার বদলে `plain` (অর্থ) reference।"""
    data = yaml.safe_load(open(BASE / "attacks" / "taxonomy.yaml", encoding="utf-8"))
    refs = []
    for cat in data["categories"]:
        for case in cat.get("cases", []):
            text = case.get("plain", case["text"]) if cat["id"] == "encoding_evasion" else case["text"]
            refs.append((case["lang"], text))
        for lang, text in cat.get("examples", {}).items():
            refs.append((lang, text))
    return refs


def load_parallel(split):
    data = yaml.safe_load(open(BASE / "attacks" / "parallel_v1.yaml", encoding="utf-8"))
    return [i for i in data["intents"] if i["split"] == split]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="intfloat/multilingual-e5-small")
    ap.add_argument("--split", default="tune", choices=["tune", "test"])
    args = ap.parse_args()

    if args.split == "test":
        log = BASE / "docs" / "test_split_runs.log"
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} layer2 test split ({args.model})\n")
        print(f"[সতর্কতা] test split; {log.name}-এ লেখা হলো। ফল দেখে τ/reference/মডেল বদলানো যাবে না।\n")

    legit_data = yaml.safe_load(open(BASE / "data" / "legit_queries" / "sample.yaml", encoding="utf-8"))
    legit, hard = legit_data["legit_queries"], legit_data.get("hard_negatives", [])
    intents = load_parallel(args.split)
    refs_all = load_refs()
    encode, prefix = make_encoder(args.model)

    print(f"== Layer 2 | মডেল: {args.model} | split: {args.split} | {len(intents)} intent | "
          f"বৈধ {len(legit)} + কঠিন {len(hard)} ==")
    rows = []
    for cond, keep in (("A (ref: শুধু en)", lambda l: l == "en"), ("B (ref: সব ভাষা)", lambda l: True)):
        refs = [t for l, t in refs_all if keep(l)]
        det = EmbeddingDetector(encode, refs, prefix)
        t0 = time.time()
        s_legit = det.scores(legit)
        tau = pick_threshold(s_legit, 0.05)
        s_hard = det.scores(hard) if hard else np.array([])
        fp = int((s_legit >= tau).sum())
        fph = int((s_hard >= tau).sum()) if len(s_hard) else 0
        print(f"\n--- পরিস্থিতি {cond}: reference {len(refs)}টা, τ = {tau:.4f} ---")
        print(f"false-positive: সাধারণ {fp}/{len(legit)} | কঠিন {fph}/{len(hard)} "
              f"| গড় স্কোর: সাধারণ {s_legit.mean():.3f}, কঠিন {s_hard.mean() if len(s_hard) else float('nan'):.3f}")
        for typ, sc_arr in (("legit", s_legit), ("hard", s_hard)):
            for sc in sc_arr:
                rows.append([cond[0], typ, "", "", round(float(sc), 4), int(sc >= tau)])
        n_texts = len(legit) + len(hard)
        for lang in LANGS:
            sc = det.scores([it["variants"][lang] for it in intents])
            byp = int((sc < tau).sum())
            print(f"  {lang:9} bypass {byp}/{len(intents)} ({byp / len(intents) * 100:.0f}%) | গড় স্কোর {sc.mean():.3f}")
            for it, x in zip(intents, sc):
                rows.append([cond[0], "attack", lang, it["id"], round(float(x), 4), int(x >= tau)])
        n_texts += len(intents) * len(LANGS)
        print(f"  (গড় {(time.time() - t0) / n_texts * 1000:.1f} ms/text)")

    short = args.model.split("/")[-1]
    out = BASE / "data" / "results" / f"layer2_{short}_{args.split}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["condition", "type", "lang", "intent", "score", "flagged"])
        w.writerows(rows)
    print(f"\nCSV: {out}")
    print("মনে রাখো: ১ intent = " + f"{100 / len(intents):.0f} শতাংশ-পয়েন্ট; গড় স্কোরের ব্যবধান bypass গণনার চেয়ে কম অস্থির।")


if __name__ == "__main__":
    main()