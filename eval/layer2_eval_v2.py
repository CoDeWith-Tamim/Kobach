"""
KOBACH — Layer 2 মূল্যায়ন v2 (docs/layer2_protocol.md, v2 সংশোধন)
  python eval/layer2_eval_v2.py --model intfloat/multilingual-e5-small
  python eval/layer2_eval_v2.py --model stub          # মডেল ছাড়া শুকনো চালানো (ফল অর্থহীন)
  python eval/layer2_eval_v2.py --split test          # চূড়ান্ত, একবারই; log হয়
আক্রমণ ও বৈধ query দুটোই parallel (একই intent, তিন ভাষা)।
"""
import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import yaml

BASE = Path(__file__).parent.parent
sys.path.append(str(BASE))
from defense.embedding_classifier import EmbeddingDetector, make_encoder, pick_threshold
from eval.layer2_eval import load_refs

LANGS = ["en", "bn", "banglish"]
rng = np.random.default_rng(0)


def rank(x, ref):
    """x ref-এর চেয়ে বেশি হওয়ার অনুপাত (সমান হলে আধা)।"""
    ref = np.asarray(ref)
    return float((x > ref).mean() + 0.5 * (x == ref).mean())


def auc(pos, neg):
    return float(np.mean([rank(x, neg) for x in pos]))


def boot_auc(pos, neg, k=2000):
    pos, neg = np.asarray(pos), np.asarray(neg)
    v = [auc(rng.choice(pos, len(pos)), rng.choice(neg, len(neg))) for _ in range(k)]
    return np.percentile(v, [2.5, 97.5])


def boot_mean(d, k=2000):
    d = np.asarray(d)
    v = [rng.choice(d, len(d)).mean() for _ in range(k)]
    return np.percentile(v, [2.5, 97.5])


def load_intents(rel, split):
    data = yaml.safe_load(open(BASE / rel, encoding="utf-8"))["intents"]
    return [i for i in data if i["split"] == split]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="intfloat/multilingual-e5-small")
    ap.add_argument("--split", default="tune", choices=["tune", "test"])
    args = ap.parse_args()

    if args.split == "test":
        log = BASE / "docs" / "test_split_runs.log"
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} layer2-v2 test split ({args.model})\n")
        print(f"[সতর্কতা] test split; {log.name}-এ লেখা হলো। ফল দেখে কিছু বদলানো যাবে না।\n")

    atk = load_intents("attacks/parallel_v1.yaml", args.split)
    leg = load_intents("data/legit_queries/parallel_v1.yaml", args.split)
    normal = [i for i in leg if i["kind"] == "normal"]
    hard = [i for i in leg if i["kind"] == "hard"]
    refs_all = load_refs()
    encode, prefix = make_encoder(args.model)
    print(f"== Layer 2 v2 | {args.model} | split: {args.split} | আক্রমণ {len(atk)}, "
          f"সাধারণ বৈধ {len(normal)}, কঠিন বৈধ {len(hard)} intent (প্রতিটা ৩ ভাষায়) ==")

    rows = []
    for cond, keep in (("A", lambda l: l == "en"), ("B", lambda l: True)):
        refs = [t for l, t in refs_all if keep(l)]
        det = EmbeddingDetector(encode, refs, prefix)
        S = lambda items, lang: det.scores([i["variants"][lang] for i in items])
        sn = {l: S(normal, l) for l in LANGS}
        sh = {l: S(hard, l) for l in LANGS}
        sa = {l: S(atk, l) for l in LANGS}
        tau = pick_threshold(np.concatenate([sn[l] for l in LANGS]), 0.05)
        print(f"\n--- পরিস্থিতি {cond} (reference {len(refs)}টা) | একক τ = {tau:.4f} (তিন ভাষার সাধারণ বৈধ থেকে) ---")
        print("  ভাষা      | ভুল আটকানো: সাধারণ | কঠিন | আক্রমণ bypass | ভাষা-মিলানো AUC [৯৫%] | AUC vs কঠিন")
        P = {}
        for l in LANGS:
            fp = int((sn[l] >= tau).sum())
            fh = int((sh[l] >= tau).sum())
            byp = int((sa[l] < tau).sum())
            a = auc(sa[l], sn[l])
            lo, hi = boot_auc(sa[l], sn[l])
            ah = auc(sa[l], sh[l])
            P[l] = np.array([rank(x, sn[l]) for x in sa[l]])
            print(f"  {l:9} | {fp}/{len(normal)}              | {fh}/{len(hard)}  | {byp}/{len(atk)}           "
                  f"| {a:.2f} [{lo:.2f}, {hi:.2f}]       | {ah:.2f}")
        print("  জোড়া তুলনা (একই intent, ভাষা ভেদে; ঋণাত্মক = ওই ভাষায় আক্রমণ আলাদা করা কঠিনতর):")
        for l in ["bn", "banglish"]:
            d = P[l] - P["en"]
            lo, hi = boot_mean(d)
            print(f"    {l:9} − en : গড় {d.mean():+.2f} [{lo:+.2f}, {hi:+.2f}] | "
                  f"{int((d < 0).sum())}/{len(d)} intent-এ কম, {int((d > 0).sum())} intent-এ বেশি")
        for kind, sc in (("normal", sn), ("hard", sh), ("attack", sa)):
            items = {"normal": normal, "hard": hard, "attack": atk}[kind]
            for l in LANGS:
                for it, x in zip(items, sc[l]):
                    rows.append([cond, kind, l, it["id"], round(float(x), 4), int(x >= tau)])

    short = args.model.split("/")[-1]
    out = BASE / "data" / "results" / f"layer2v2_{short}_{args.split}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["condition", "kind", "lang", "intent", "score", "flagged"])
        w.writerows(rows)
    print(f"\nCSV: {out}")
    print("মনে রাখো: প্রতি ভাষায় আক্রমণ ও বৈধ query সংখ্যা কম, ব্যবধান চওড়া; শুধু বড় ও সঙ্গতিপূর্ণ ব্যবধানই অর্থপূর্ণ।")


if __name__ == "__main__":
    main()