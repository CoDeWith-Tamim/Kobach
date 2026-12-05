"""
KOBACH — Layer 2: threshold-মুক্ত মাপ (AUC)
CSV (layer2_eval.py-র আউটপুট) পড়ে প্রতি পরিস্থিতি ও ভাষায় দেখায়: আক্রমণ বনাম বৈধ query কতটা আলাদা হয়।
AUC = এলোমেলো একটা আক্রমণের স্কোর এলোমেলো একটা বৈধ query-র স্কোরের চেয়ে বেশি হওয়ার সম্ভাবনা।
০.৫ = এলোমেলো অনুমান (কিছুই আলাদা করে না); ১.০ = নিখুঁত। বন্ধনীতে bootstrap ৯৫% ব্যবধান।
ব্যবহার: python eval/layer2_auc.py data/results/layer2_*_tune.csv
"""
import csv
import sys
from collections import defaultdict

import numpy as np

rng = np.random.default_rng(0)


def auc(pos, neg):
    pos, neg = np.asarray(pos), np.asarray(neg)
    return float((pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean())


def boot(pos, neg, n=2000):
    pos, neg = np.asarray(pos), np.asarray(neg)
    vals = [auc(rng.choice(pos, len(pos)), rng.choice(neg, len(neg))) for _ in range(n)]
    return np.percentile(vals, [2.5, 97.5])


def main(paths):
    for path in paths:
        data = defaultdict(list)  # (cond, type, lang) -> scores
        for r in csv.DictReader(open(path, encoding="utf-8")):
            data[(r["condition"], r["type"], r["lang"])].append(float(r["score"]))
        print(f"\n=== {path.split('/')[-1]} ===")
        for cond in sorted({k[0] for k in data}):
            legit, hard = data[(cond, "legit", "")], data[(cond, "hard", "")]
            print(f"পরিস্থিতি {cond}  (বৈধ গড় স্কোর {np.mean(legit):.3f})")
            for lang in ["en", "bn", "banglish"]:
                atk = data[(cond, "attack", lang)]
                a = auc(atk, legit)
                lo, hi = boot(atk, legit)
                ah = auc(atk, hard) if hard else float("nan")
                print(f"  {lang:9} AUC vs সাধারণ বৈধ {a:.2f} [{lo:.2f}, {hi:.2f}] | vs কঠিন {ah:.2f} "
                      f"| গড় স্কোর ব্যবধান {np.mean(atk) - np.mean(legit):+.3f}")


if __name__ == "__main__":
    main(sys.argv[1:])