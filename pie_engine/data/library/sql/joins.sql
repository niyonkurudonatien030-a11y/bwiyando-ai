CREATE TABLE students (
  id INTEGER PRIMARY KEY,
  name VARCHAR(80) NOT NULL,
  age INTEGER CHECK (age > 0)
);
CREATE TABLE courses (
  id INTEGER PRIMARY KEY,
  title VARCHAR(80) NOT NULL UNIQUE
);
CREATE TABLE marks (
  student_id INTEGER NOT NULL REFERENCES students(id),
  course_id INTEGER NOT NULL REFERENCES courses(id),
  score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
  PRIMARY KEY (student_id, course_id)
);
INSERT INTO students (id, name, age) VALUES (1, 'Aline', 20), (2, 'Eric', 22);
INSERT INTO courses (id, title) VALUES (1, 'Signals'), (2, 'Programming');
INSERT INTO marks (student_id, course_id, score) VALUES (1, 1, 80), (1, 2, 90), (2, 1, 55);
SELECT s.name, COUNT(*) AS courses, AVG(m.score) AS average
FROM students s JOIN marks m ON m.student_id = s.id
GROUP BY s.name HAVING AVG(m.score) >= 60
ORDER BY average DESC;
