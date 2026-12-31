import json

data = {"name": "Aline", "marks": [60, 80]}
with open("student.json", "w", encoding="utf-8") as f:
    json.dump(data, f)
with open("student.json", encoding="utf-8") as f:
    print(json.load(f)["marks"])
