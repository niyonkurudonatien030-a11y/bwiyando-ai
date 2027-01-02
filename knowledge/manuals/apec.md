# Bwiyando APEC (version 0.1.0)

APEC plans, writes, compiles, runs, repairs and tests programs. It answers in four steps:
understand the request into a task representation, ask or assume what is missing, write the program from a recipe or a verified example, then check it with real tools and report only what the checks proved.

## What its recipes write, checked on this machine

### What does APEC do for a marks analysis request?
APEC handles 'marks_analysis' with the recipe in pie/apec/generation/emitters.py. It writes: c, cpp, javascript, python. Planned steps: collect_input, validate_input, calculate_average, identify_passed_students, report_results. Checked now: python: verified; c: verified; cpp: verified; javascript: verified.

### What does APEC do for a average request?
APEC handles 'average' with the recipe in pie/apec/generation/emitters.py. It writes: c, cpp, javascript, python. Planned steps: collect_input, validate_input, calculate_average, report_results. Checked now: python: verified; c: verified; cpp: verified; javascript: verified.

### What does APEC do for a statistics request?
APEC handles 'statistics' with the recipe in pie/apec/generation/emitters.py. It writes: c, cpp, javascript, python. Planned steps: collect_input, validate_input, calculate_statistics, report_results. Checked now: python: verified; c: verified; cpp: verified; javascript: verified.

### What does APEC do for a factorial request?
APEC handles 'factorial' with the recipe in pie/apec/generation/emitters.py. It writes: c, cpp, javascript, python. Planned steps: collect_input, validate_number, compute_factorial, report_results. Checked now: python: verified; c: verified; cpp: verified; javascript: verified.

### What does APEC do for a fibonacci request?
APEC handles 'fibonacci' with the recipe in pie/apec/generation/emitters.py. It writes: c, cpp, javascript, python. Planned steps: collect_input, validate_number, compute_series, report_results. Checked now: python: verified; c: verified; cpp: verified; javascript: verified.

### What does APEC do for a primes request?
APEC handles 'primes' with the recipe in pie/apec/generation/emitters.py. It writes: c, cpp, javascript, python. Planned steps: collect_input, validate_number, sieve, report_results. Checked now: python: verified; c: verified; cpp: verified; javascript: verified.

### What does APEC do for a number checks request?
APEC handles 'number_checks' with the recipe in pie/apec/generation/emitters.py. It writes: c, cpp, javascript, python. Planned steps: collect_input, validate_number, check_property, report_results. Checked now: python: verified; c: verified; cpp: verified; javascript: verified.

### What does APEC do for a search sort request?
APEC handles 'search_sort' with the recipe in pie/apec/generation/emitters.py. It writes: javascript, python. Planned steps: collect_input, sort_values, search_value, report_results. Checked now: python: verified; javascript: verified.

### What does APEC do for a string tools request?
APEC handles 'string_tools' with the recipe in pie/apec/generation/emitters.py. It writes: python. Planned steps: collect_input, process_text, count_items, report_results. Checked now: python: verified.

### What does APEC do for a matrix request?
APEC handles 'matrix' with the recipe in pie/apec/generation/emitters.py. It writes: no recipe writes this family yet. Planned steps: read_matrix, compute_matrix, report_results. Nothing was compiled on this machine, so this is the design, not a proof.

### What does APEC do for a number base request?
APEC handles 'number_base' with the recipe in pie/apec/generation/emitters.py. It writes: c, cpp, python. Planned steps: collect_input, convert_base, report_results. Checked now: python: verified; c: verified; cpp: verified.

### What does APEC do for a file records request?
APEC handles 'file_records' with the recipe in pie/apec/generation/emitters.py. It writes: python. Planned steps: open_file, write_file, read_file, report_results. Checked now: python: verified.

### What does APEC do for a oop class request?
APEC handles 'oop_class' with the recipe in pie/apec/generation/emitters.py. It writes: python. Planned steps: define_class, use_objects, report_results. Checked now: python: verified.

### What does APEC do for a database crud request?
APEC handles 'database_crud' with the recipe in pie/apec/generation/emitters.py. It writes: sql. Planned steps: create_table, insert_rows, select_rows, report_results. Checked now: sql: verified.

### What does APEC do for a calculator request?
APEC handles 'calculator' with the recipe in pie/apec/generation/emitters.py. It writes: no recipe writes this family yet. Planned steps: collect_input, validate_input, report_results. Nothing was compiled on this machine, so this is the design, not a proof.

### What does APEC do for a unit converter request?
APEC handles 'unit_converter' with the recipe in pie/apec/generation/emitters.py. It writes: python. Planned steps: collect_input, convert_base, report_results. Checked now: python: verified.

### What does APEC do for a web page request?
APEC handles 'web_page' with the recipe in pie/apec/generation/emitters.py. It writes: no recipe writes this family yet. Planned steps: build_page. Nothing was compiled on this machine, so this is the design, not a proof.

### What does APEC do for a general request?
APEC handles 'general' with the recipe in pie/apec/generation/emitters.py. It writes: no recipe writes this family yet. Planned steps: collect_input, report_results. Nothing was compiled on this machine, so this is the design, not a proof.

## Routes
POST /api/v1/apec/plan, POST /api/v1/apec/recall, POST /api/v1/apec/review, POST /api/v1/apec/solve, GET /api/v1/apec/stats

## Verdict words
verified: This python program was compiled and run, and it printed the answer your request asks for (the cases in the plan passed, 1 attempt). | ran: The program ran without crashing. The output was not compared with a reference answer, so read it and check it yourself. | compiled: The compiler accepted the program. It was not run, so its behaviour is not proved. | syntax-ok: The code passed a syntax check. It was not compiled, not run and not tested here — that is a review, not a verified solution. | failed: This did not pass the checks. The error is shown exactly as the tool reported it.

## Knowledge store: {'solutions': 0, 'lessons': 0, 'by_language': {}}

_Generated by training/apec_manual.py at engine version 0.1.0. Rebuild it after changing a recipe._
