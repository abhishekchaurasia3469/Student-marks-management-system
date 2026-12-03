(() => {
  "use strict";

  const SUBJECTS = ["Mathematics", "Science", "English", "History", "Computer"];
  const AVATAR_COLORS = ["avatar-violet", "avatar-blue", "avatar-peach", "avatar-mint", "avatar-pink"];
  let students = [];
  let stats = { total: 0, classAverage: 0, passing: 0, topper: null };
  let toastTimer;
  let searchTimer;

  const $ = (selector) => document.querySelector(selector);
  const tableBody = $("#student-table-body");
  const dialog = $("#student-dialog");
  const form = $("#student-form");

  async function requestJson(url, options = {}) {
    const response = await fetch(url, {
      ...options,
      headers: { "Content-Type": "application/json", ...options.headers }
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "The request could not be completed.");
    return payload;
  }

  async function refreshStudents() {
    const params = new URLSearchParams({
      search: $("#search-input").value.trim(),
      grade: $("#grade-filter").value,
      sort: $("#sort-select").value
    });
    const result = await requestJson(`/api/students?${params}`);
    students = result.students;
    stats = result.stats;
    render();
  }

  function createStudentRow(student, index) {
    const row = document.createElement("tr");
    const initials = student.name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();

    const studentCell = document.createElement("td");
    const nameBlock = document.createElement("div");
    nameBlock.className = "student-cell";
    const avatar = document.createElement("div");
    avatar.className = `avatar student-avatar ${AVATAR_COLORS[index % AVATAR_COLORS.length]}`;
    avatar.textContent = initials;
    const identity = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = student.name;
    const subjects = document.createElement("span");
    subjects.textContent = `${SUBJECTS.length} subjects`;
    identity.append(name, subjects);
    nameBlock.append(avatar, identity);
    studentCell.append(nameBlock);

    const rollCell = document.createElement("td");
    rollCell.textContent = student.roll;
    const classCell = document.createElement("td");
    classCell.textContent = student.className;
    const averageCell = document.createElement("td");
    averageCell.className = "average-cell";
    averageCell.textContent = `${student.average.toFixed(1)}%`;
    const gradeCell = document.createElement("td");
    const grade = document.createElement("span");
    grade.className = `grade-pill grade-${student.grade === "A+" ? "Aplus" : student.grade}`;
    grade.textContent = student.grade;
    gradeCell.append(grade);
    const statusCell = document.createElement("td");
    const status = document.createElement("span");
    status.className = `status-pill ${student.passed ? "status-passing" : "status-needs"}`;
    status.textContent = student.passed ? "Passing" : "Needs support";
    statusCell.append(status);
    const actionsCell = document.createElement("td");
    const actions = document.createElement("div");
    actions.className = "row-actions";
    const edit = document.createElement("button");
    edit.className = "row-action";
    edit.type = "button";
    edit.setAttribute("aria-label", `Edit ${student.name}`);
    edit.title = "Edit marks";
    edit.textContent = "✎";
    edit.addEventListener("click", () => openDialog(student));
    const remove = document.createElement("button");
    remove.className = "row-action";
    remove.type = "button";
    remove.setAttribute("aria-label", `Delete ${student.name}`);
    remove.title = "Delete student";
    remove.textContent = "×";
    remove.addEventListener("click", () => deleteStudent(student));
    actions.append(edit, remove);
    actionsCell.append(actions);
    row.append(studentCell, rollCell, classCell, averageCell, gradeCell, statusCell, actionsCell);
    return row;
  }

  function renderStats() {
    $("#total-students").textContent = String(stats.total);
    $("#class-average").textContent = stats.classAverage.toFixed(1);
    $("#passing-count").textContent = String(stats.passing);
    $("#passing-total").textContent = String(stats.total);

    const topperElement = $("#top-performer");
    topperElement.replaceChildren();
    if (!stats.topper) {
      const avatar = document.createElement("div");
      avatar.className = "avatar avatar-topper";
      avatar.textContent = "—";
      const details = document.createElement("div");
      const name = document.createElement("strong");
      name.textContent = "No students yet";
      const hint = document.createElement("span");
      hint.textContent = "Add a student to get started";
      details.append(name, hint);
      topperElement.append(avatar, details);
      return;
    }

    const topper = stats.topper;
    const initials = topper.name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
    const avatar = document.createElement("div");
    avatar.className = "avatar avatar-topper";
    avatar.textContent = initials;
    const details = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = topper.name;
    const average = document.createElement("span");
    average.textContent = `${topper.average.toFixed(1)}% average`;
    details.append(name, average);
    topperElement.append(avatar, details);
  }

  function render() {
    renderStats();
    tableBody.replaceChildren(...students.map(createStudentRow));
    const empty = students.length === 0;
    $("#empty-state").classList.toggle("visible", empty);
    $("#empty-title").textContent = stats.total ? "No matching students" : "Your class starts here";
    $("#empty-copy").textContent = stats.total
      ? "Try changing your search or filters."
      : "Add your first student to start tracking marks and grades.";
    $("#empty-add-button").hidden = stats.total > 0;
    $("#results-count").textContent = `Showing ${students.length} of ${stats.total} student${stats.total === 1 ? "" : "s"}`;
  }

  function openDialog(student = null) {
    $("#form-error").textContent = "";
    $("#edit-id").value = student ? student.id : "";
    $("#dialog-title").textContent = student ? "Edit student" : "Add student";
    $("#save-student").textContent = student ? "Save changes" : "Save student";
    $("#student-name").value = student ? student.name : "";
    $("#student-roll").value = student ? student.roll : "";
    $("#student-class").value = student ? student.className : "";
    $("#marks-grid").replaceChildren(...SUBJECTS.map((subject) => {
      const label = document.createElement("label");
      label.textContent = subject;
      const input = document.createElement("input");
      input.type = "number";
      input.min = "0";
      input.max = "100";
      input.step = "any";
      input.required = true;
      input.dataset.subject = subject;
      input.placeholder = "0–100";
      input.value = student ? String(student.marks[subject]) : "";
      label.append(input);
      return label;
    }));
    dialog.showModal();
    $("#student-name").focus();
  }

  function closeDialog() {
    dialog.close();
    form.reset();
  }

  async function saveStudent(event) {
    event.preventDefault();
    const name = $("#student-name").value.trim();
    const roll = $("#student-roll").value.trim();
    const className = $("#student-class").value.trim();
    const editId = $("#edit-id").value;
    const marks = {};
    for (const input of $("#marks-grid").querySelectorAll("input")) {
      const value = input.value.trim();
      const mark = Number(value);
      if (!value || !Number.isFinite(mark) || mark < 0 || mark > 100) {
        $("#form-error").textContent = "Enter a mark from 0 to 100 for every subject.";
        input.focus();
        return;
      }
      marks[input.dataset.subject] = mark;
    }
    if (!name || !roll || !className) {
      $("#form-error").textContent = "Name, roll number, and class are all required.";
      return;
    }

    const saveButton = $("#save-student");
    saveButton.disabled = true;
    try {
      const payload = { name, roll, className, marks };
      await requestJson(editId ? `/api/students/${encodeURIComponent(editId)}` : "/api/students", {
        method: editId ? "PUT" : "POST",
        body: JSON.stringify(payload)
      });
      closeDialog();
      await refreshStudents();
      showToast(editId ? "Student record updated." : "Student added to your class.");
    } catch (error) {
      $("#form-error").textContent = error.message;
    } finally {
      saveButton.disabled = false;
    }
  }

  async function deleteStudent(student) {
    if (!window.confirm(`Delete ${student.name}'s student record?`)) return;
    try {
      await requestJson(`/api/students/${encodeURIComponent(student.id)}`, { method: "DELETE" });
      await refreshStudents();
      showToast("Student record deleted.");
    } catch (error) {
      showToast(error.message);
    }
  }

  function showToast(message) {
    const toast = $("#toast");
    toast.textContent = message;
    toast.classList.add("show");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => toast.classList.remove("show"), 3000);
  }

  async function lookupRoll(event) {
    event.preventDefault();
    const roll = $("#roll-lookup").value.trim();
    const output = $("#binary-search-result");
    if (!roll) {
      output.className = "search-result failure";
      output.textContent = "Enter a roll number to search.";
      return;
    }
    try {
      const result = await requestJson(`/api/lookup?roll=${encodeURIComponent(roll)}`);
      if (result.student) {
        output.className = "search-result success";
        output.textContent = `Found ${result.student.name} · ${result.student.grade} (${result.student.average.toFixed(1)}%) · ${result.comparisons} comparison${result.comparisons === 1 ? "" : "s"}.`;
      } else {
        output.className = "search-result failure";
        output.textContent = `No match · ${result.comparisons} comparison${result.comparisons === 1 ? "" : "s"} across ${result.total} record${result.total === 1 ? "" : "s"}.`;
      }
    } catch (error) {
      output.className = "search-result failure";
      output.textContent = error.message;
    }
  }

  function init() {
    $("#welcome-date").textContent = new Intl.DateTimeFormat("en-US", {
      weekday: "long", month: "long", day: "numeric", year: "numeric"
    }).format(new Date()).toLocaleUpperCase();
    $("#marks-grid").replaceChildren(...SUBJECTS.map((subject) => {
      const label = document.createElement("label");
      label.textContent = subject;
      const input = document.createElement("input");
      input.type = "number";
      input.min = "0";
      input.max = "100";
      input.step = "any";
      input.required = true;
      input.dataset.subject = subject;
      input.placeholder = "0–100";
      label.append(input);
      return label;
    }));

    $("#add-student-button").addEventListener("click", () => openDialog());
    $("#empty-add-button").addEventListener("click", () => openDialog());
    $("#close-dialog").addEventListener("click", closeDialog);
    $("#cancel-dialog").addEventListener("click", closeDialog);
    form.addEventListener("submit", saveStudent);
    $("#search-input").addEventListener("input", () => {
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => refreshStudents().catch((error) => showToast(error.message)), 180);
    });
    $("#grade-filter").addEventListener("change", () => refreshStudents().catch((error) => showToast(error.message)));
    $("#sort-select").addEventListener("change", () => refreshStudents().catch((error) => showToast(error.message)));
    $("#clear-filters").addEventListener("click", () => {
      $("#search-input").value = "";
      $("#grade-filter").value = "";
      $("#sort-select").value = "marks-desc";
      refreshStudents().catch((error) => showToast(error.message));
    });
    $("#export-button").addEventListener("click", () => {
      window.location.assign("/api/export.csv");
    });
    $("#binary-search-form").addEventListener("submit", lookupRoll);
    document.addEventListener("keydown", (event) => {
      if (event.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName) && !dialog.open) {
        event.preventDefault();
        $("#search-input").focus();
      }
      if (event.key === "Escape" && dialog.open) closeDialog();
    });
    document.querySelectorAll(".nav-item").forEach((item) => item.addEventListener("click", () => {
      document.querySelectorAll(".nav-item").forEach((navItem) => navItem.classList.remove("active"));
      item.classList.add("active");
    }));
    refreshStudents().catch((error) => showToast(error.message));
  }

  init();
})();
