import csv, json, os, tempfile

rows = [{"name": "Aline", "mark": 82}, {"name": "Eric", "mark": 67}]
path = os.path.join(tempfile.mkdtemp(), "marks.csv")
with open(path, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["name", "mark"])
    writer.writeheader()
    writer.writerows(rows)
with open(path, newline="", encoding="utf-8") as f:
    loaded = [{"name": r["name"], "mark": int(r["mark"])} for r in csv.DictReader(f)]
print(json.dumps(loaded))
print("average", sum(r["mark"] for r in loaded) / len(loaded))
