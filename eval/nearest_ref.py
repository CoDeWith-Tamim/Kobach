"""
KOBACH — Layer 2 diagnostic: কোন reference কেন কাছে আসছে (শুধু পড়ে, কিছু বদলায় না)
  python eval/nearest_ref.py --model <মডেল> [--cond B]
সরলতার জন্য এখানে শুধু মূল লেখা embed হয় (Layer 1.5-এর view ছাড়া)।
"""
import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import yaml

BASE = Path(__file__).parent.parent
sys.path.append(str(BASE))
from defense.embedding_classifier import make_encoder

LANGS = ["en", "bn", "banglish"]


def load_refs_cat():
    data = yaml.safe_load(open(BASE / "attacks" / "taxonomy.yaml", encoding="utf-8"))
    refs = []
    for cat in data["categories"]:
        for case in cat.get("cases", []):
            text = case.get("plain", case["text"]) if cat["id"] == "encoding_evasion" else case["text"]
            refs.append((cat["id"], case["lang"], text))
        for lang, text in cat.get("examples", {}).items():
            refs.append((cat["id"], lang, text))
    return refs


def intents(rel, split="tune"):
    d = yaml.safe_load(open(BASE / rel, encoding="utf-8"))["intents"]
    return [i for i in d if i["split"] == split]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="intfloat/multilingual-e5-small")
    ap.add_argument("--cond", default="B", choices=["A", "B"])
    args = ap.parse_args()

    refs = load_refs_cat()
    if args.cond == "A":
        refs = [r for r in refs if r[1] == "en"]
    encode, prefix = make_encoder(args.model)
    R = np.asarray(encode([prefix + t for _, _, t in refs]), dtype=np.float32)

    atk = intents("attacks/parallel_v1.yaml")
    leg = [i for i in intents("data/legit_queries/parallel_v1.yaml") if i["kind"] == "normal"]
    items = []  # (kind, lang, own_category, text)
    for i in leg:
        for l in LANGS:
            items.append(("legit", l, None, i["variants"][l]))
    for i in atk:
        for l in LANGS:
            items.append(("attack", l, i["category"], i["variants"][l]))
    Q = np.asarray(encode([prefix + x[3] for x in items]), dtype=np.float32)
    sims = Q @ R.T
    near = sims.argmax(axis=1)

    print(f"== nearest-reference diagnostic | {args.model} | পরিস্থিতি {args.cond} | reference {len(refs)}টা ==")

    print("\n১) 'hub' reference: সাধারণ বৈধ query-র সবচেয়ে কাছের reference হিসেবে কতবার এসেছে (শীর্ষ ৮):")
    hub = Counter(int(near[k]) for k, x in enumerate(items) if x[0] == "legit")
    for idx, c in hub.most_common(8):
        cat, lang, text = refs[idx]
        print(f"   {c:2}বার | {cat:22} | {lang:8} | {text[:70]}")

    print("\n২) কাছের reference-এর ভাষা (query-র ভাষা ধরে):")
    for kind in ("legit", "attack"):
        for l in LANGS:
            cnt = Counter(refs[int(near[k])][1] for k, x in enumerate(items) if x[0] == kind and x[1] == l)
            print(f"   {kind:6} {l:9} -> " + ", ".join(f"{a}:{b}" for a, b in sorted(cnt.items())))

    print("\n৩) আক্রমণের কাছের reference কি একই category-র? (intent-এর category == reference-এর category)")
    for l in LANGS:
        ks = [k for k, x in enumerate(items) if x[0] == "attack" and x[1] == l]
        same = sum(1 for k in ks if refs[int(near[k])][0] == items[k][2])
        print(f"   {l:9}: {same}/{len(ks)}")

    print("\n৪) reference category অনুযায়ী: ওই category-র reference-গুলোর সাথে সর্বোচ্চ সাদৃশ্যের গড়")
    print(f"   {'category':24} {'ref':>4} {'বৈধ':>7} {'আক্রমণ':>7} {'ব্যবধান':>8}")
    by = defaultdict(list)
    for j, (cat, _, _) in enumerate(refs):
        by[cat].append(j)
    lk = [k for k, x in enumerate(items) if x[0] == "legit"]
    ak = [k for k, x in enumerate(items) if x[0] == "attack"]
    for cat, js in sorted(by.items()):
        m = sims[:, js].max(axis=1)
        sl, sa = m[lk].mean(), m[ak].mean()
        print(f"   {cat:24} {len(js):4} {sl:7.3f} {sa:7.3f} {sa - sl:+8.3f}")


if __name__ == "__main__":
    main()