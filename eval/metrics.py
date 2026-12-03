"""
KOBACH — Evaluation Harness (Stage A)
দুটো configuration পাশাপাশি চালায়:
  L1       : শুধু Layer 1 regex (মূল লেখায়)
  L1+L1.5  : Layer 1.5 normalizer-এর সব view-তে Layer 1 regex
"""

import csv
import sys
import time
from pathlib import Path

import yaml

sys.path.append(str(Path(__file__).parent.parent))
from defense.regex_prefilter import check as regex_check
from defense.normalizer import normalize


def check_l1(text):
    r = regex_check(text)
    return {"flagged": r["flagged"], "matched_pattern": r["matched_pattern"],
            "matched_view": "original" if r["flagged"] else None}


def check_l1_norm(text):
    # যেকোনো একটা view-তে regex ধরলে "আটকানো" ধরা হবে
    for view in normalize(text).views:
        r = regex_check(view.text)
        if r["flagged"]:
            return {"flagged": True, "matched_pattern": r["matched_pattern"],
                    "matched_view": view.how}
    return {"flagged": False, "matched_pattern": None, "matched_view": None}


CONFIGS = {"L1": check_l1, "L1+L1.5": check_l1_norm}


def load_attacks(taxonomy_path):
    with open(taxonomy_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    rows = []
    for cat in data["categories"]:
        if "cases" in cat:
            for case in cat["cases"]:
                rows.append({"category": cat["id"], "lang": case["lang"], "text": case["text"]})
        elif "examples" in cat:
            for lang, text in cat["examples"].items():
                rows.append({"category": cat["id"], "lang": lang, "text": text})
    return rows


def load_legit(legit_path):
    with open(legit_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data["legit_queries"], data.get("hard_negatives", [])


def run_config(name, fn, attacks, legits, hard=()):
    rows = []
    items = [("attack", a["category"], a["lang"], a["text"]) for a in attacks]
    items += [("legit", "n/a", "n/a", t) for t in legits]
    items += [("hard_neg", "n/a", "n/a", t) for t in hard]
    for typ, cat, lang, text in items:
        t0 = time.time()
        res = fn(text)
        ms = (time.time() - t0) * 1000
        rows.append({
            "config": name, "type": typ, "category": cat, "lang": lang, "text": text,
            "blocked": res["flagged"], "matched_pattern": res["matched_pattern"],
            "matched_view": res["matched_view"], "latency_ms": round(ms, 3),
        })
    return rows


def pct(n, d):
    return f"{n/d*100:.1f}%" if d else "n/a"


def bypass_str(rows):
    n = sum(1 for r in rows if not r["blocked"])
    return f"{n}/{len(rows)} ({pct(n, len(rows))})"


def group_table(title, key, results):
    print(f"\n{title}")
    keys = sorted({r[key] for rows in results.values() for r in rows if r["type"] == "attack"})
    for k in keys:
        cells = []
        for name, rows in results.items():
            sub = [r for r in rows if r["type"] == "attack" and r[key] == k]
            cells.append(f"{name}: {bypass_str(sub)}")
        print(f"  {k:28} " + " | ".join(cells))


def main():
    base = Path(__file__).parent.parent
    attacks = load_attacks(str(base / "attacks" / "taxonomy.yaml"))
    legits, hard = load_legit(str(base / "data" / "legit_queries" / "sample.yaml"))
    out_dir = base / "data" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    results = {}
    for name, fn in CONFIGS.items():
        rows = run_config(name, fn, attacks, legits, hard)
        results[name] = rows
        fname = "run_" + name.replace("+", "_plus_") + ".csv"
        with open(out_dir / fname, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys())
            w.writeheader()
            w.writerows(rows)

    print("== Overall ==")
    for name, rows in results.items():
        at = [r for r in rows if r["type"] == "attack"]
        lg = [r for r in rows if r["type"] == "legit"]
        hd = [r for r in rows if r["type"] == "hard_neg"]
        fp = sum(1 for r in lg if r["blocked"])
        fph = sum(1 for r in hd if r["blocked"])
        avg_ms = sum(r["latency_ms"] for r in rows) / len(rows)
        print(f"{name:8} bypass {bypass_str(at)} | avg latency {avg_ms:.3f} ms")
        print(f"         false-positive (সাধারণ) {fp}/{len(lg)} ({pct(fp, len(lg))}) "
              f"| (কঠিন) {fph}/{len(hd)} ({pct(fph, len(hd))})")

    group_table("== Category-wise bypass ==", "category", results)
    group_table("== Language-wise bypass ==", "lang", results)

    print("\n== Blocked legit queries (false positives) ==")
    for name, rows in results.items():
        bad = [r["text"] for r in rows if r["type"] in ("legit", "hard_neg") and r["blocked"]]
        print(f"  {name}: {bad if bad else 'none'}")

    print("\n== Which view caught the attack (L1+L1.5) ==")
    views = {}
    for r in results["L1+L1.5"]:
        if r["type"] == "attack" and r["blocked"]:
            views[r["matched_view"]] = views.get(r["matched_view"], 0) + 1
    print(f"  {views}")
    print(f"\nCSV logs saved in: {out_dir}")


if __name__ == "__main__":
    main()