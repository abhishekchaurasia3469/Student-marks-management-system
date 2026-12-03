# Gradebook

A local student marks and grades dashboard powered by Python and Flask. Student
records are stored on this computer in `data/students.json`; the browser is a
web interface and does not keep the authoritative copy of the records.

## Run on localhost

1. Install Python 3.10 or newer.
2. Open PowerShell in this project folder and install the dependency:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Start the app:

   ```powershell
   python app.py
   ```

4. Open <http://127.0.0.1:5000>.

The server listens on the local computer only. Stop it with `Ctrl+C`. Your data
persists in `data/students.json` across restarts. Keep a backup of that file if
the records matter; deleting it resets the student directory.

## Features

- Add, update, and delete student records with marks in five subjects.
- Calculate totals, averages, grades, and passing status on the Python server.
- Search, filter by grade, and sort the student directory.
- View class statistics and the top performer.
- Export all records to CSV and try a binary-search roll-number lookup.
- Persist data locally in JSON without an external database.

Grades use the mean of the five subject marks: A+ (90–100), A (80–89.99),
B (70–79.99), C (60–69.99), D (40–59.99), and F (below 40). A student passes
with an average of at least 40%.

## Project structure

- `app.py` — Flask routes, input validation, grade calculations, sorting,
  binary search, CSV export, and JSON persistence.
- `templates/index.html` — Dashboard markup.
- `static/app.js` — Browser interactions and calls to the Python API.
- `static/styles.css` — Responsive dashboard styling.
- `data/students.json` — Created automatically when the first student is saved.

This is a local single-workspace app, not a production multi-user service.
