"""Engine: decomposition. One big request becomes named steps with what each needs and how it is
tested. The step list is what the code generator and the test engine both follow."""
STEP_PURPOSE = {
    "collect_input": "read the values the person supplies",
    "read_values": "read values from the chosen source",
    "validate_input": "refuse values that cannot be used",
    "calculate_average": "add the values and divide by how many",
    "calculate_total": "add the values",
    "calculate_statistics": "find sum, smallest, largest and average",
    "identify_passed_students": "compare each value with the pass mark",
    "list_failed": "collect the values that did not reach the pass mark",
    "report_results": "print what the request asked for",
    "validate_number": "check the value is in range before working",
    "compute_factorial": "multiply down from n to 1",
    "compute_series": "build the sequence term by term",
    "sieve": "mark the multiples so only primes remain",
    "check_property": "test the property that was asked about",
    "search_value": "look for the value and remember where it was",
    "sort_values": "put the values in order",
    "process_text": "change the text as the request says",
    "count_items": "count what was found",
    "read_matrix": "read the grid rows",
    "compute_matrix": "apply the grid operation",
    "convert_base": "convert between number bases",
    "open_file": "open the file safely",
    "write_file": "write the records out",
    "read_file": "read the records back",
    "define_class": "describe the object and its behaviour",
    "use_objects": "create objects and call the methods",
    "create_table": "create the table with its columns",
    "insert_rows": "add sample rows",
    "select_rows": "read rows back, filtered",
    "join_tables": "bring two tables together",
    "build_page": "write the page files",
    "show_menu": "offer the choices",
    "repeat_menu": "loop until the person chooses to stop",
}

FAMILY_STEPS = {
    "marks_analysis": ["collect_input", "validate_input", "calculate_average", "identify_passed_students", "report_results"],
    "average": ["collect_input", "validate_input", "calculate_average", "report_results"],
    "statistics": ["collect_input", "validate_input", "calculate_statistics", "report_results"],
    "factorial": ["collect_input", "validate_number", "compute_factorial", "report_results"],
    "fibonacci": ["collect_input", "validate_number", "compute_series", "report_results"],
    "primes": ["collect_input", "validate_number", "sieve", "report_results"],
    "number_checks": ["collect_input", "validate_number", "check_property", "report_results"],
    "search_sort": ["collect_input", "sort_values", "search_value", "report_results"],
    "string_tools": ["collect_input", "process_text", "count_items", "report_results"],
    "matrix": ["read_matrix", "compute_matrix", "report_results"],
    "number_base": ["collect_input", "convert_base", "report_results"],
    "file_records": ["open_file", "write_file", "read_file", "report_results"],
    "oop_class": ["define_class", "use_objects", "report_results"],
    "database_crud": ["create_table", "insert_rows", "select_rows", "report_results"],
    "calculator": ["collect_input", "validate_input", "report_results"],
    "unit_converter": ["collect_input", "convert_base", "report_results"],
    "web_page": ["build_page"],
    "general": ["collect_input", "report_results"],
}

ADDED = {"menu": ["show_menu", "repeat_menu"], "file_output": ["write_file"], "tests": [], "class": ["define_class"],
         "recursion": [], "join": ["join_tables"]}


def steps_for(ir):
    """The ordered operations this task needs, given its features."""
    ops = list(FAMILY_STEPS.get(ir.family, FAMILY_STEPS["general"]))
    for feature in ir.features:
        for extra in ADDED.get(feature, []):
            if extra not in ops:
                ops.append(extra)
    if "write_file" in ops and "open_file" not in ops:
        ops.insert(ops.index("write_file"), "open_file")
    if ir.inputs.get("source") == "file" and "read_file" not in ops and ir.family not in ("file_records", "web_page"):
        ops.insert(0, "read_file")
    seen, ordered = set(), []
    for op in ops:
        if op not in seen:
            seen.add(op)
            ordered.append(op)
    return ordered


def detail(name, language):
    return {"name": name, "language": language, "purpose": STEP_PURPOSE.get(name, "carry out this step"),
            "unit": True}


def decompose(ir):
    """Writes the operations into the IR and returns the readable step list."""
    ops = steps_for(ir)
    if not ops:                      # never hand the generator an empty plan
        ops = list(FAMILY_STEPS["general"])
    ir.operations = ops
    ir.unknowns = [u for u in ir.unknowns if u.get("field") != "operations"]
    return [detail(o, ir.language) for o in ops]
