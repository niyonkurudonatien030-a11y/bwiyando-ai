SELECT 'Muraho!';

CREATE TABLE numbers (n INTEGER);
INSERT INTO numbers VALUES (1), (2), (3), (4), (5);

SELECT n * n FROM numbers ORDER BY n;
SELECT 'Sum: ' || SUM(n * n) FROM numbers;
