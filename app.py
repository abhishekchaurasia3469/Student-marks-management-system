import csv
import io
import json
import os
import re
import tempfile
import threading
import uuid
from pathlib import Path

from flask import Flask, jsonify, make_response, render_template, request


SUBJECTS = ("Mathematics", "Science", "English", "History", "Computer")
GRADES = ("A+", "A", "B", "C", "D", "F")
SORTS = ("marks-desc", "name-asc", "roll-asc")
DATA_FILE = Path(__file__).resolve().parent / "data" / "students.json"
_data_lock = threading.RLock()

app = Flask(__name__)
app.config["DATA_FILE"] = DATA_FILE


def _load_students():
    path = Path(app.config["DATA_FILE"])
    with _data_lock:
        if not path.exists():
            return []
        with path.open("r", encoding="utf-8") as file:
            students = json.load(file)
    if not isinstance(students, list):
        raise ValueError("Student data must be a JSON list.")
    return students


def _save_students(students):
    path = Path(app.config["DATA_FILE"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with _data_lock:
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=path.parent, delete=False
            ) as file:
                temporary_path = Path(file.name)
                json.dump(students, file, ensure_ascii=False, indent=2)
                file.write("\n")
            os.replace(temporary_path, path)
        except OSError:
            if temporary_path and temporary_path.exists():
                temporary_path.unlink()
            raise


def _summary(student):
    total = sum(student["marks"][subject] for subject in SUBJECTS)
    average = total / len(SUBJECTS)
    if average >= 90:
        grade = "A+"
    elif average >= 80:
        grade = "A"
    elif average >= 70:
        grade = "B"
    elif average >= 60:
        grade = "C"
    elif average >= 40:
        grade = "D"
    else:
        grade = "F"
    return {
        "total": total,
        "average": average,
        "grade": grade,
        "passed": average >= 40,
    }


def _natural_key(value):
    parts = tuple(
        (1, int(part)) if part.isdigit() else (0, part.casefold())
        for part in re.split(r"(\d+)", value)
    )
    return (*parts, (2, value.casefold()))


def _merge_sort(items, compare):
    if len(items) < 2:
        return items[:]
    middle = len(items) // 2
    left = _merge_sort(items[:middle], compare)
    right = _merge_sort(items[middle:], compare)
    merged = []
    left_index = right_index = 0
    while left_index < len(left) and right_index < len(right):
        if compare(left[left_index], right[right_index]) <= 0:
            merged.append(left[left_index])
            left_index += 1
        else:
            merged.append(right[right_index])
            right_index += 1
    return merged + left[left_index:] + right[right_index:]


def _student_record(student):
    return {**student, **_summary(student)}


def _validate_student(payload):
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object."

    name = payload.get("name")
    roll = payload.get("roll")
    class_name = payload.get("className")
    if not all(isinstance(value, str) for value in (name, roll, class_name)):
        return None, "Name, roll number, and class are all required."
    name, roll, class_name = name.strip(), roll.strip(), class_name.strip()
    if not name or not roll or not class_name:
        return None, "Name, roll number, and class are all required."
    if len(name) > 70 or len(roll) > 20 or len(class_name) > 30:
        return None, "Name, roll number, or class exceeds the allowed length."

    raw_marks = payload.get("marks")
    if not isinstance(raw_marks, dict):
        return None, "Marks must be provided for every subject."
    marks = {}
    for subject in SUBJECTS:
        mark = raw_marks.get(subject)
        if isinstance(mark, bool) or not isinstance(mark, (int, float)):
            return None, f"Enter a numeric mark from 0 to 100 for {subject}."
        if not 0 <= mark <= 100:
            return None, f"Enter a mark from 0 to 100 for {subject}."
        marks[subject] = mark

    return {"name": name, "roll": roll, "className": class_name, "marks": marks}, None


def _stats(students):
    count = len(students)
    passing = sum(1 for student in students if _summary(student)["passed"])
    average = (
        sum(_summary(student)["average"] for student in students) / count
        if count
        else 0
    )
    topper = None
    if students:
        topper = _merge_sort(
            students,
            lambda left, right: _summary(right)["average"]
            - _summary(left)["average"],
        )[0]
        topper = _student_record(topper)
    return {
        "total": count,
        "classAverage": average,
        "passing": passing,
        "topper": topper,
    }


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/students")
def list_students():
    students = _load_students()
    query = request.args.get("search", "").strip().casefold()
    grade_filter = request.args.get("grade", "")
    sort_mode = request.args.get("sort", "marks-desc")

    filtered = [
        student
        for student in students
        if (not query or query in student["name"].casefold() or query in student["roll"].casefold())
        and (not grade_filter or _summary(student)["grade"] == grade_filter)
    ]
    comparators = {
        "marks-desc": lambda left, right: _summary(right)["average"]
        - _summary(left)["average"]
        or (left["name"].casefold() > right["name"].casefold())
        - (left["name"].casefold() < right["name"].casefold()),
        "name-asc": lambda left, right: (left["name"].casefold() > right["name"].casefold())
        - (left["name"].casefold() < right["name"].casefold()),
        "roll-asc": lambda left, right: (_natural_key(left["roll"]) > _natural_key(right["roll"]))
        - (_natural_key(left["roll"]) < _natural_key(right["roll"])),
    }
    ordered = _merge_sort(filtered, comparators.get(sort_mode, comparators["marks-desc"]))
    return jsonify(
        students=[_student_record(student) for student in ordered],
        stats=_stats(students),
    )


@app.post("/api/students")
def create_student():
    payload, error = _validate_student(request.get_json(silent=True))
    if error:
        return jsonify(error=error), 400
    with _data_lock:
        students = _load_students()
        if any(student["roll"].casefold() == payload["roll"].casefold() for student in students):
            return jsonify(error="That roll number is already assigned to another student."), 409
        student = {"id": str(uuid.uuid4()), **payload}
        students.append(student)
        _save_students(students)
    return jsonify(student=_student_record(student)), 201


@app.put("/api/students/<student_id>")
def update_student(student_id):
    payload, error = _validate_student(request.get_json(silent=True))
    if error:
        return jsonify(error=error), 400
    with _data_lock:
        students = _load_students()
        existing = next((student for student in students if student["id"] == student_id), None)
        if existing is None:
            return jsonify(error="Student record was not found."), 404
        if any(
            student["id"] != student_id
            and student["roll"].casefold() == payload["roll"].casefold()
            for student in students
        ):
            return jsonify(error="That roll number is already assigned to another student."), 409
        updated = {"id": student_id, **payload}
        _save_students([updated if student["id"] == student_id else student for student in students])
    return jsonify(student=_student_record(updated))


@app.delete("/api/students/<student_id>")
def delete_student(student_id):
    with _data_lock:
        students = _load_students()
        remaining = [student for student in students if student["id"] != student_id]
        if len(remaining) == len(students):
            return jsonify(error="Student record was not found."), 404
        _save_students(remaining)
    return jsonify(message="Student record deleted.")


@app.get("/api/lookup")
def lookup_student():
    roll = request.args.get("roll", "").strip()
    if not roll:
        return jsonify(error="Enter a roll number to search."), 400
    ordered = _merge_sort(
        _load_students(),
        lambda left, right: (_natural_key(left["roll"]) > _natural_key(right["roll"]))
        - (_natural_key(left["roll"]) < _natural_key(right["roll"])),
    )
    low, high, comparisons = 0, len(ordered) - 1, 0
    target = _natural_key(roll)
    while low <= high:
        middle = (low + high) // 2
        comparisons += 1
        current = _natural_key(ordered[middle]["roll"])
        if current == target:
            return jsonify(student=_student_record(ordered[middle]), comparisons=comparisons, total=len(ordered))
        if current < target:
            low = middle + 1
        else:
            high = middle - 1
    return jsonify(student=None, comparisons=comparisons, total=len(ordered))


@app.get("/api/export.csv")
def export_csv():
    students = _load_students()
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Name", "Roll number", "Class", *SUBJECTS, "Total", "Average (%)", "Grade", "Status"])
    for student in students:
        summary = _summary(student)
        writer.writerow(
            [
                student["name"],
                student["roll"],
                student["className"],
                *(student["marks"][subject] for subject in SUBJECTS),
                summary["total"],
                f'{summary["average"]:.1f}',
                summary["grade"],
                "Passing" if summary["passed"] else "Needs support",
            ]
        )
    response = make_response("\ufeff" + output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = 'attachment; filename="student-marks.csv"'
    return response


@app.errorhandler(OSError)
def handle_storage_error(error):
    app.logger.exception("Student data storage operation failed", exc_info=error)
    return jsonify(error="Could not access student data storage. Check the data folder permissions."), 500


@app.errorhandler(json.JSONDecodeError)
def handle_corrupt_data(error):
    app.logger.exception("Student data file contains invalid JSON", exc_info=error)
    return jsonify(error="Student data file is invalid. Please repair or restore data/students.json."), 500


@app.errorhandler(ValueError)
def handle_invalid_data_file(error):
    app.logger.exception("Student data file has an invalid structure", exc_info=error)
    return jsonify(error="Student data file must contain a JSON list."), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
