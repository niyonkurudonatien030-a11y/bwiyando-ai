"""Reads the labelled file and says, family by family, how well the parser matches it.

Accuracy on its own hides things: one big family can be 90% right while two small ones are never
recognised. So this prints precision, recall and F1 per family, separately for strong labels and weak
ones, and it writes the misses to training/apec_data/apec_audit.json for triage.

Run:  python3 training/apec_audit.py
"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apec_common as C                                          # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "apec_data")


def load(name):
    path = os.path.join(DATA, name)
    opener = C.gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def scores(rows):
    families = sorted({r["family"] for r in rows} | {r["predicted"] for r in rows})
    out = {}
    for family in families:
        gold = [r for r in rows if r["family"] == family]
        said = [r for r in rows if r["predicted"] == family]
        right = [r for r in gold if r["predicted"] == family]
        precision = len(right) / len(said) if said else 0.0
        recall = len(right) / len(gold) if gold else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        out[family] = {"gold": len(gold), "predicted": len(said), "correct": len(right),
                       "precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3)}
    return out


def report(rows, title):
    strong = [r for r in rows if r.get("label_basis") in ("title", "language", "authored")]
    weak = [r for r in rows if r.get("label_basis") in ("description", "topic")]
    print(f"\n=== {title} ===")
    for label, part in (("strong labels", strong), ("weak labels", weak), ("all", rows)):
        if not part:
            continue
        hit = sum(r["agree"] for r in part)
        print(f"  {label:13} {hit}/{len(part)} = {hit / len(part):.1%}")
    print(f"  language     {sum(r['language'] == r['predicted_language'] for r in rows)}/{len(rows)}")
    table = scores(rows)
    print(f"\n  {'family':16}{'gold':>5}{'pred':>6}{'right':>7}{'prec':>7}{'recall':>8}{'f1':>7}")
    for family, s in sorted(table.items(), key=lambda kv: (kv[1]["f1"], -kv[1]["gold"])):
        print(f"  {family:16}{s['gold']:>5}{s['predicted']:>6}{s['correct']:>7}"
              f"{s['precision']:>7.2f}{s['recall']:>8.2f}{s['f1']:>7.2f}")
    worst = collections.Counter((r["family"], r["predicted"]) for r in rows if not r["agree"])
    print("\n  most common misses (gold -> predicted):")
    for (gold, predicted), n in worst.most_common(10):
        example = next(r["request"][:64] for r in rows if r["family"] == gold and r["predicted"] == predicted)
        print(f"    {n:3}  {gold:14} -> {predicted:14}  {example}")
    return table, dict(worst)


if __name__ == "__main__":
    rows = load("apec_family_labels.jsonl.gz")
    library = [r for r in rows if r["source"] == "library"]
    authored = [r for r in rows if r["source"] == "authored"]
    table_lib, miss_lib = report(library, f"PIE verified library ({len(library)} records)")
    table_auth, miss_auth = report(authored, f"authored requests ({len(authored)}, rw/fr marked lang_draft)")
    out = {"generated": "training/apec_audit.py", "records": len(rows),
           "library": {"accuracy": round(sum(r["agree"] for r in library) / max(len(library), 1), 3),
                       "per_family": table_lib, "misses": {f"{k[0]}->{k[1]}": v for k, v in miss_lib.items()}},
           "authored": {"accuracy": round(sum(r["agree"] for r in authored) / max(len(authored), 1), 3),
                        "per_family": table_auth, "misses": {f"{k[0]}->{k[1]}": v for k, v in miss_auth.items()}}
    }
    with open(os.path.join(DATA, "apec_audit.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(f"\nwrote {os.path.relpath(os.path.join(DATA, 'apec_audit.json'), os.path.dirname(DATA))}")
    print("Fix order: fix the recipe of the family with the worst f1, then re-run apec_audit.py.")
