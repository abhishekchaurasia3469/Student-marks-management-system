import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from app import SUBJECTS, app


class GradebookApiTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        app.config["TESTING"] = True
        app.config["DATA_FILE"] = Path(self.directory.name) / "students.json"
        self.client = app.test_client()

    def tearDown(self):
        self.directory.cleanup()

    def student_payload(self, name="Aisha Sharma", roll="2025-001", marks=None):
        return {
            "name": name,
            "roll": roll,
            "className": "Grade 10A",
            "marks": marks or {subject: 90 for subject in SUBJECTS},
        }

    def create_student(self, **kwargs):
        response = self.client.post("/api/students", json=self.student_payload(**kwargs))
        self.assertEqual(response.status_code, 201)
        return response.get_json()["student"]

    def test_create_summary_persists_and_lists_student(self):
        student = self.create_student()
        self.assertEqual(student["grade"], "A+")
        self.assertEqual(student["average"], 90)
        self.assertTrue(student["passed"])

        saved = json.loads(Path(app.config["DATA_FILE"]).read_text(encoding="utf-8"))
        self.assertEqual(saved[0]["id"], student["id"])
        result = self.client.get("/api/students").get_json()
        self.assertEqual(result["stats"]["total"], 1)
        self.assertEqual(result["stats"]["topper"]["name"], "Aisha Sharma")

    def test_duplicate_roll_and_out_of_range_marks_are_rejected(self):
        self.create_student()
        duplicate = self.client.post(
            "/api/students",
            json=self.student_payload(name="Another Student"),
        )
        self.assertEqual(duplicate.status_code, 409)

        invalid_marks = {subject: 75 for subject in SUBJECTS}
        invalid_marks["Science"] = 101
        invalid = self.client.post(
            "/api/students",
            json=self.student_payload(roll="2025-002", marks=invalid_marks),
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("0 to 100", invalid.get_json()["error"])

    def test_update_delete_filter_sort_lookup_and_csv(self):
        first = self.create_student(roll="student-10")
        self.create_student(name="Ben Clark", roll="student-2", marks={s: 50 for s in SUBJECTS})

        found = self.client.get("/api/lookup?roll=student-2").get_json()
        self.assertEqual(found["student"]["name"], "Ben Clark")
        filtered = self.client.get("/api/students?grade=D").get_json()
        self.assertEqual([student["name"] for student in filtered["students"]], ["Ben Clark"])
        ordered = self.client.get("/api/students?sort=roll-asc").get_json()
        self.assertEqual([student["roll"] for student in ordered["students"]], ["student-2", "student-10"])

        update = self.client.put(
            f"/api/students/{first['id']}",
            json=self.student_payload(name="Aisha Updated", roll="student-10"),
        )
        self.assertEqual(update.status_code, 200)
        self.assertEqual(update.get_json()["student"]["name"], "Aisha Updated")

        export = self.client.get("/api/export.csv")
        self.assertEqual(export.status_code, 200)
        rows = list(csv.reader(io.StringIO(export.get_data(as_text=True).lstrip("\ufeff"))))
        self.assertEqual(rows[0][0:3], ["Name", "Roll number", "Class"])
        self.assertEqual(len(rows), 3)

        deleted = self.client.delete(f"/api/students/{first['id']}")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.get("/api/students").get_json()["stats"]["total"], 1)

    def test_home_page_uses_flask_template(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"/static/styles.css", response.data)


if __name__ == "__main__":
    unittest.main()
