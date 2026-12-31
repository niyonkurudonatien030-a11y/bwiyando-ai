import sqlite3

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT NOT NULL, mark INTEGER)")
db.executemany("INSERT INTO students (name, mark) VALUES (?, ?)", [("Aline", 80), ("Eric", 55)])
for row in db.execute("SELECT name, mark FROM students WHERE mark >= ? ORDER BY mark DESC", (50,)):
    print(row)
