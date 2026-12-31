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
CREATE INDEX idx_marks_course ON marks(course_id);
CREATE VIEW top_marks AS
  SELECT student_id, score FROM marks WHERE score > (SELECT AVG(score) FROM marks);
BEGIN;
INSERT INTO students (id, name, age) VALUES (3, 'Temp', 30);
ROLLBACK;
SELECT COUNT(*) AS students FROM students;
SELECT student_id, score FROM top_marks ORDER BY score DESC;
