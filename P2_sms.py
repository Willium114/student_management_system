#!/usr/bin/env python3
"""
Student Management System (Tkinter + SQLite)
Title: Early Childhood Development ECD Sakwar
Prepared By: Shahkar Javed

- Fixed: treeview column/value alignment (each DB field shows in its correct column)
- Improved UI: header, stat cards, two-column form layout, colored buttons
- Double-click a student in View/Search to load for editing
- Lightweight DB schema check (adds missing columns)
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
from datetime import datetime
import re
import csv
import os

DB_FILE = "students.db"


class StudentManagementSystem:
    def __init__(self, root):
        self.root = root
        self.root.title("Early Childhood Development ECD Sakwar")
        self.root.geometry("1200x780")
        self.root.minsize(1000, 650)
        self.root.configure(bg="#f4f7fb")

        # DB connection and schema
        self.conn = sqlite3.connect(DB_FILE)
        self.cursor = self.conn.cursor()
        self._ensure_schema()

        # editing state
        self.current_edit_dbid = None

        # variables for form
        self.var_student_id = tk.StringVar()
        self.var_first_name = tk.StringVar()
        self.var_father_name = tk.StringVar()
        self.var_last_name = tk.StringVar()
        self.var_course = tk.StringVar()
        self.var_mode = tk.StringVar()
        self.var_instructor = tk.StringVar(value="Mam Abida Javed")
        self.var_duration = tk.StringVar()
        self.var_fee = tk.StringVar()
        self.var_fee_status = tk.StringVar()
        self.var_class_time = tk.StringVar()
        self.var_search = tk.StringVar()

        # build UI
        self._build_header()
        self._build_notebook_tabs()
        self._reset_form()
        self._load_students()
        self._update_dashboard()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # --------------------
    # Database schema & helpers
    # --------------------
    def _ensure_schema(self):
        """
        Ensure the students table exists with the required columns.
        Add missing columns if necessary.
        """
        # Create basic table with id if not exists
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT
            )
        """)
        self.conn.commit()

        # desired columns and types
        desired = {
            "student_id": "TEXT",
            "first_name": "TEXT",
            "last_name": "TEXT",
            "father_name": "TEXT",
            "course": "TEXT",
            "mode": "TEXT",
            "instructor": "TEXT",
            "duration": "TEXT",
            "fee": "REAL",
            "fee_status": "TEXT",
            "class_time": "TEXT",
            "date_added": "TEXT"
        }

        existing = [r[1] for r in self.cursor.execute("PRAGMA table_info(students)").fetchall()]

        # If old column 'time' exists, copy into class_time (best-effort)
        if "time" in existing and "class_time" not in existing:
            try:
                self.cursor.execute("ALTER TABLE students ADD COLUMN class_time TEXT")
            except sqlite3.OperationalError:
                pass
            try:
                self.cursor.execute("UPDATE students SET class_time = time WHERE (class_time IS NULL OR class_time = '') AND (time IS NOT NULL AND time <> '')")
            except Exception:
                pass
            self.conn.commit()
            existing = [r[1] for r in self.cursor.execute("PRAGMA table_info(students)").fetchall()]

        # Add missing desired columns
        for col, typ in desired.items():
            if col not in existing:
                try:
                    self.cursor.execute(f"ALTER TABLE students ADD COLUMN {col} {typ}")
                    self.conn.commit()
                except sqlite3.OperationalError:
                    pass

        # Create unique index on student_id
        try:
            self.cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_students_student_id ON students(student_id)")
            self.conn.commit()
        except Exception:
            pass

    def _next_student_id(self):
        """Return next STD### based on existing student_id patterns."""
        self.cursor.execute("SELECT student_id FROM students WHERE student_id LIKE 'STD%'")
        rows = [r[0] for r in self.cursor.fetchall() if r[0]]
        maxn = 0
        for s in rows:
            m = re.match(r"^STD0*([0-9]+)$", s)
            if m:
                try:
                    n = int(m.group(1))
                    if n > maxn:
                        maxn = n
                except Exception:
                    pass
        return f"STD{maxn + 1:03d}"

    # --------------------
    # UI: header + notebook
    # --------------------
    def _build_header(self):
        header = tk.Frame(self.root, bg="#0b5fa5", height=84)
        header.pack(fill="x")
        header.pack_propagate(False)

        title = tk.Label(header, text="EARLY CHILDHOOD DEVELOPMENT (ECD) - SAKWAR",
                         font=("Segoe UI", 18, "bold"), bg="#0b5fa5", fg="white")
        title.pack(side="left", padx=18)

        subtitle = tk.Label(header, text="Prepared By: Shahkar Javed", font=("Segoe UI", 11), bg="#0b5fa5", fg="#dbeeff")
        subtitle.pack(side="left", padx=12)

        actions = tk.Frame(header, bg="#0b5fa5")
        actions.pack(side="right", padx=12)
        ttk.Style().configure("Header.TButton", foreground="white")
        b1 = tk.Button(actions, text="Export CSV", command=self._export_csv, bg="#7b61ff", fg="white", bd=0, padx=12, pady=6, cursor="hand2")
        b1.pack(side="right", padx=6)
        b2 = tk.Button(actions, text="Refresh", command=self._on_refresh, bg="#f39c12", fg="white", bd=0, padx=12, pady=6, cursor="hand2")
        b2.pack(side="right", padx=6)

    def _build_notebook_tabs(self):
        style = ttk.Style()
        # ttk theme tweaks
        try:
            style.theme_use('clam')
        except Exception:
            pass

        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True, padx=12, pady=(12, 12))

        self._build_dashboard_tab()
        self._build_add_tab()
        self._build_view_tab()
        self._build_search_tab()

    # --------------------
    # Dashboard tab
    # --------------------
    def _build_dashboard_tab(self):
        self.tab_dashboard = tk.Frame(self.nb, bg="#f4f7fb")
        self.nb.add(self.tab_dashboard, text="Dashboard")

        lbl = tk.Label(self.tab_dashboard, text="Dashboard", font=("Segoe UI", 16, "bold"), bg="#f4f7fb")
        lbl.pack(anchor="w", padx=16, pady=(12, 6))

        cards = tk.Frame(self.tab_dashboard, bg="#f4f7fb")
        cards.pack(fill="x", padx=16, pady=8)

        self.card_total = self._stat_card(cards, "Total Students", "#1e88e5")
        self.card_morning = self._stat_card(cards, "Morning Students", "#2ecc71")
        self.card_evening = self._stat_card(cards, "Evening Students", "#f39c12")
        self.card_paid = self._stat_card(cards, "Fees Paid (PKR)", "#9b59b6")
        self.card_pending = self._stat_card(cards, "Fees Pending (PKR)", "#e74c3c")

        for c in (self.card_total, self.card_morning, self.card_evening, self.card_paid, self.card_pending):
            c.pack(side="left", padx=8, pady=8, expand=True, fill="x")

    def _stat_card(self, parent, title, color):
        frame = tk.Frame(parent, bg=color, height=92)
        frame.pack_propagate(False)
        tk.Label(frame, text=title, bg=color, fg="white", font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=12, pady=(8, 0))
        val = tk.Label(frame, text="0", bg=color, fg="white", font=("Segoe UI", 18, "bold"))
        val.pack(anchor="w", padx=12, pady=(4, 10))
        frame.value_label = val
        return frame

    def _update_dashboard(self):
        # counts
        self.cursor.execute("SELECT COUNT(*) FROM students")
        total = self.cursor.fetchone()[0] or 0
        self.cursor.execute("SELECT COUNT(*) FROM students WHERE mode='Morning'")
        morning = self.cursor.fetchone()[0] or 0
        self.cursor.execute("SELECT COUNT(*) FROM students WHERE mode='Evening'")
        evening = self.cursor.fetchone()[0] or 0
        # sums
        self.cursor.execute("SELECT COALESCE(SUM(CAST(fee AS REAL)),0) FROM students WHERE fee_status='Paid'")
        paid = self.cursor.fetchone()[0] or 0
        self.cursor.execute("SELECT COALESCE(SUM(CAST(fee AS REAL)),0) FROM students WHERE fee_status='Pending'")
        pending = self.cursor.fetchone()[0] or 0

        self.card_total.value_label.config(text=str(total))
        self.card_morning.value_label.config(text=str(morning))
        self.card_evening.value_label.config(text=str(evening))
        self.card_paid.value_label.config(text=f"{paid:.0f}")
        self.card_pending.value_label.config(text=f"{pending:.0f}")

    # --------------------
    # Add / Manage tab (two-column row layout)
    # --------------------
    def _build_add_tab(self):
        self.tab_add = tk.Frame(self.nb, bg="#ffffff")
        self.nb.add(self.tab_add, text="Add / Manage Student")

        header = tk.Label(self.tab_add, text="Add / Manage Student", font=("Segoe UI", 14, "bold"), bg="#ffffff")
        header.pack(anchor="w", padx=16, pady=(12, 6))

        form = tk.Frame(self.tab_add, bg="#ffffff")
        form.pack(fill="x", padx=16, pady=12)

        # Row 0
        tk.Label(form, text="Student ID", bg="#ffffff").grid(row=0, column=0, sticky="w", padx=6, pady=8)
        ent_sid = ttk.Entry(form, textvariable=self.var_student_id, state="readonly", width=30)
        ent_sid.grid(row=0, column=1, sticky="w", padx=6, pady=8)

        tk.Label(form, text="Father Name", bg="#ffffff").grid(row=0, column=2, sticky="w", padx=6, pady=8)
        ttk.Entry(form, textvariable=self.var_father_name, width=30).grid(row=0, column=3, sticky="w", padx=6, pady=8)

        # Row 1
        tk.Label(form, text="First Name", bg="#ffffff").grid(row=1, column=0, sticky="w", padx=6, pady=8)
        ttk.Entry(form, textvariable=self.var_first_name, width=30).grid(row=1, column=1, sticky="w", padx=6, pady=8)
        tk.Label(form, text="Last Name", bg="#ffffff").grid(row=1, column=2, sticky="w", padx=6, pady=8)
        ttk.Entry(form, textvariable=self.var_last_name, width=30).grid(row=1, column=3, sticky="w", padx=6, pady=8)

        # Row 2
        tk.Label(form, text="Course", bg="#ffffff").grid(row=2, column=0, sticky="w", padx=6, pady=8)
        course_cb = ttk.Combobox(form, textvariable=self.var_course, values=[
            "Early Childhood Development (ECD)",
            "Computer Basics & Advance",
            "Silai & Karai"
        ], state="readonly", width=28)
        course_cb.grid(row=2, column=1, sticky="w", padx=6, pady=8)

        tk.Label(form, text="Mode", bg="#ffffff").grid(row=2, column=2, sticky="w", padx=6, pady=8)
        mode_cb = ttk.Combobox(form, textvariable=self.var_mode, values=["Morning", "Evening"], state="readonly", width=28)
        mode_cb.grid(row=2, column=3, sticky="w", padx=6, pady=8)

        # Row 3
        tk.Label(form, text="Instructor", bg="#ffffff").grid(row=3, column=0, sticky="w", padx=6, pady=8)
        instr_cb = ttk.Combobox(form, textvariable=self.var_instructor, values=["Mam Abida Javed"], state="readonly", width=28)
        instr_cb.grid(row=3, column=1, sticky="w", padx=6, pady=8)

        tk.Label(form, text="Duration", bg="#ffffff").grid(row=3, column=2, sticky="w", padx=6, pady=8)
        dur_cb = ttk.Combobox(form, textvariable=self.var_duration, values=["3 - Months", "6 - Months"], state="readonly", width=28)
        dur_cb.grid(row=3, column=3, sticky="w", padx=6, pady=8)

        # Row 4
        tk.Label(form, text="Course Fee (PKR)", bg="#ffffff").grid(row=4, column=0, sticky="w", padx=6, pady=8)
        fee_cb = ttk.Combobox(form, textvariable=self.var_fee, values=["2000", "2500", "3000"], state="readonly", width=28)
        fee_cb.grid(row=4, column=1, sticky="w", padx=6, pady=8)

        tk.Label(form, text="Fee Status", bg="#ffffff").grid(row=4, column=2, sticky="w", padx=6, pady=8)
        fee_status_cb = ttk.Combobox(form, textvariable=self.var_fee_status, values=["Paid", "Pending"], state="readonly", width=28)
        fee_status_cb.grid(row=4, column=3, sticky="w", padx=6, pady=8)

        # Row 5
        tk.Label(form, text="Class Time", bg="#ffffff").grid(row=5, column=0, sticky="w", padx=6, pady=8)
        time_cb = ttk.Combobox(form, textvariable=self.var_class_time, values=["09:00 AM", "11:00 AM", "02:00 PM", "04:00 PM"], state="readonly", width=28)
        time_cb.grid(row=5, column=1, sticky="w", padx=6, pady=8)

        # equal column weight
        for c in range(4):
            form.grid_columnconfigure(c, weight=1)

        # buttons frame
        btns = tk.Frame(self.tab_add, bg="#ffffff")
        btns.pack(fill="x", padx=16, pady=(6, 16))

        add_btn = tk.Button(btns, text="➕ Add Student", bg="#2ecc71", fg="white", bd=0, padx=14, pady=8, cursor="hand2", command=self._add_student)
        add_btn.pack(side="left", padx=8)
        update_btn = tk.Button(btns, text="✏️ Update Student", bg="#3498db", fg="white", bd=0, padx=14, pady=8, cursor="hand2", command=self._update_student)
        update_btn.pack(side="left", padx=8)
        delete_btn = tk.Button(btns, text="🗑 Delete Student", bg="#e74c3c", fg="white", bd=0, padx=14, pady=8, cursor="hand2", command=self._delete_student)
        delete_btn.pack(side="left", padx=8)
        clear_btn = tk.Button(btns, text="🧹 Clear Form", bg="#6c757d", fg="white", bd=0, padx=14, pady=8, cursor="hand2", command=self._reset_form)
        clear_btn.pack(side="left", padx=8)

        hint = tk.Label(self.tab_add, text="Tip: Double-click a student in View Students to load it here for editing.", bg="#ffffff", fg="#555")
        hint.pack(anchor="w", padx=18)

    # --------------------
    # View tab
    # --------------------
    def _build_view_tab(self):
        self.tab_view = tk.Frame(self.nb, bg="#ffffff")
        self.nb.add(self.tab_view, text="View Students")

        toolbar = tk.Frame(self.tab_view, bg="#ffffff")
        toolbar.pack(fill="x", padx=12, pady=(12, 6))
        tk.Button(toolbar, text="🔄 Refresh", bg="#f39c12", fg="white", bd=0, padx=10, pady=6, cursor="hand2", command=self._on_refresh).pack(side="left", padx=6)
        tk.Button(toolbar, text="📤 Export CSV", bg="#7b61ff", fg="white", bd=0, padx=10, pady=6, cursor="hand2", command=self._export_csv).pack(side="left", padx=6)

        cols = ("student_id", "name", "father_name", "course", "mode", "duration", "fee", "fee_status", "class_time", "date_added")
        self.tree = ttk.Treeview(self.tab_view, columns=cols, show="headings", selectmode="browse")
        headings = ["Student ID", "Name", "Father Name", "Course", "Mode", "Duration", "Fee (PKR)", "Fee Status", "Class Time", "Date Added"]
        for col, head in zip(cols, headings):
            self.tree.heading(col, text=head)
            self.tree.column(col, width=120, anchor="center")
        self.tree.column("name", width=160, anchor="w")
        self.tree.column("course", width=200, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=12, pady=10)

        # bind double click
        self.tree.bind("<Double-1>", self._on_tree_double_click)

    # --------------------
    # Search tab
    # --------------------
    def _build_search_tab(self):
        self.tab_search = tk.Frame(self.nb, bg="#ffffff")
        self.nb.add(self.tab_search, text="Search Student")

        top = tk.Frame(self.tab_search, bg="#ffffff")
        top.pack(fill="x", padx=12, pady=12)
        tk.Label(top, text="Search by Student ID or Name:", bg="#ffffff").pack(side="left", padx=(0, 8))
        ttk.Entry(top, textvariable=self.var_search, width=36).pack(side="left", padx=(0, 8))
        tk.Button(top, text="🔍 Search", bg="#2ecc71", fg="white", bd=0, padx=10, pady=6, cursor="hand2", command=self._on_search).pack(side="left")

        cols = ("student_id", "name", "father_name", "course", "mode", "duration", "fee", "fee_status", "class_time", "date_added")
        self.search_tree = ttk.Treeview(self.tab_search, columns=cols, show="headings")
        for col, head in zip(cols, ["Student ID", "Name", "Father Name", "Course", "Mode", "Duration", "Fee (PKR)", "Fee Status", "Class Time", "Date Added"]):
            self.search_tree.heading(col, text=head)
            self.search_tree.column(col, width=110, anchor="center")
        self.search_tree.column("name", width=150, anchor="w")
        self.search_tree.pack(fill="both", expand=True, padx=12, pady=8)
        self.search_tree.bind("<Double-1>", self._on_search_tree_double_click)

    # --------------------
    # CRUD operations
    # --------------------
    def _add_student(self):
        # validate
        if not self.var_first_name.get().strip():
            messagebox.showwarning("Validation", "First name is required.")
            return
        if not self.var_course.get().strip():
            messagebox.showwarning("Validation", "Course is required.")
            return
        try:
            fee_val = float(self.var_fee.get()) if self.var_fee.get() else 0.0
        except ValueError:
            messagebox.showwarning("Validation", "Fee must be a number.")
            return

        sid = self.var_student_id.get().strip() or self._next_student_id()
        date_added = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            self.cursor.execute("""
                INSERT INTO students (student_id, first_name, last_name, father_name, course, mode, instructor, duration, fee, fee_status, class_time, date_added)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                sid,
                self.var_first_name.get().strip(),
                self.var_last_name.get().strip(),
                self.var_father_name.get().strip(),
                self.var_course.get().strip(),
                self.var_mode.get().strip(),
                self.var_instructor.get().strip(),
                self.var_duration.get().strip(),
                fee_val,
                self.var_fee_status.get().strip(),
                self.var_class_time.get().strip(),
                date_added
            ))
            self.conn.commit()
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "Student ID already exists. Please generate a new ID or clear form.")
            return

        messagebox.showinfo("Success", "Student added.")
        self._reset_form()
        self._load_students()
        self._update_dashboard()

    def _update_student(self):
        if not self.current_edit_dbid:
            messagebox.showwarning("Select", "Double-click a student in View Students to load and edit.")
            return
        try:
            fee_val = float(self.var_fee.get()) if self.var_fee.get() else 0.0
        except ValueError:
            messagebox.showwarning("Validation", "Fee must be numeric.")
            return

        try:
            self.cursor.execute("""
                UPDATE students
                SET student_id=?, first_name=?, last_name=?, father_name=?, course=?, mode=?, instructor=?, duration=?, fee=?, fee_status=?, class_time=?
                WHERE id=?
            """, (
                self.var_student_id.get().strip(),
                self.var_first_name.get().strip(),
                self.var_last_name.get().strip(),
                self.var_father_name.get().strip(),
                self.var_course.get().strip(),
                self.var_mode.get().strip(),
                self.var_instructor.get().strip(),
                self.var_duration.get().strip(),
                fee_val,
                self.var_fee_status.get().strip(),
                self.var_class_time.get().strip(),
                self.current_edit_dbid
            ))
            self.conn.commit()
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "Student ID already exists (duplicate).")
            return

        messagebox.showinfo("Updated", "Student updated.")
        self._reset_form()
        self._load_students()
        self._update_dashboard()

    def _delete_student(self):
        if not self.current_edit_dbid:
            messagebox.showwarning("Select", "Double-click a student in View Students to load and delete.")
            return
        if not messagebox.askyesno("Confirm", "Delete this student? This cannot be undone."):
            return
        self.cursor.execute("DELETE FROM students WHERE id=?", (self.current_edit_dbid,))
        self.conn.commit()
        messagebox.showinfo("Deleted", "Student deleted.")
        self._reset_form()
        self._load_students()
        self._update_dashboard()

    # --------------------
    # Loading & selection helpers
    # --------------------
    def _load_students(self):
        # clear tree
        try:
            items = self.tree.get_children()
        except Exception:
            return
        for it in items:
            self.tree.delete(it)

        self.cursor.execute("""SELECT id, student_id, first_name, last_name, father_name, course, mode, duration, fee, fee_status, class_time, date_added
                               FROM students ORDER BY date_added DESC""")
        rows = self.cursor.fetchall()
        for r in rows:
            dbid = r[0]
            student_id = r[1] or ""
            full_name = (f"{r[2] or ''} {r[3] or ''}").strip()
            father = r[4] or ""
            course = r[5] or ""
            mode = r[6] or ""
            duration = r[7] or ""
            fee = f"{int(r[8])}" if r[8] is not None and str(r[8]).strip() != "" else ""
            fee_status = r[9] or ""
            class_time = r[10] or ""
            date_added = (r[11] or "")[:19]
            # insert with iid = dbid so later double-click can fetch by id
            self.tree.insert("", "end", iid=str(dbid), values=(student_id, full_name, father, course, mode, duration, fee, fee_status, class_time, date_added))

    def _on_tree_double_click(self, event):
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        try:
            self.cursor.execute("SELECT id, student_id, first_name, last_name, father_name, course, mode, instructor, duration, fee, fee_status, class_time FROM students WHERE id=?", (iid,))
            r = self.cursor.fetchone()
        except Exception:
            return
        if not r:
            return
        self.current_edit_dbid = r[0]
        self.var_student_id.set(r[1] or "")
        self.var_first_name.set(r[2] or "")
        self.var_last_name.set(r[3] or "")
        self.var_father_name.set(r[4] or "")
        self.var_course.set(r[5] or "")
        self.var_mode.set(r[6] or "")
        self.var_instructor.set(r[7] or "Mam Abida Javed")
        self.var_duration.set(r[8] or "")
        self.var_fee.set(str(int(r[9])) if r[9] is not None and str(r[9]).strip() != "" else "")
        self.var_fee_status.set(r[10] or "")
        self.var_class_time.set(r[11] or "")
        # switch to add tab for editing convenience
        self.nb.select(self.tab_add)

    def _on_search_tree_double_click(self, event):
        sel = self.search_tree.selection()
        if not sel:
            return
        iid = sel[0]
        try:
            self.cursor.execute("SELECT id, student_id, first_name, last_name, father_name, course, mode, instructor, duration, fee, fee_status, class_time FROM students WHERE id=?", (iid,))
            r = self.cursor.fetchone()
        except Exception:
            return
        if not r:
            return
        self.current_edit_dbid = r[0]
        self.var_student_id.set(r[1] or "")
        self.var_first_name.set(r[2] or "")
        self.var_last_name.set(r[3] or "")
        self.var_father_name.set(r[4] or "")
        self.var_course.set(r[5] or "")
        self.var_mode.set(r[6] or "")
        self.var_instructor.set(r[7] or "Mam Abida Javed")
        self.var_duration.set(r[8] or "")
        self.var_fee.set(str(int(r[9])) if r[9] is not None and str(r[9]).strip() != "" else "")
        self.var_fee_status.set(r[10] or "")
        self.var_class_time.set(r[11] or "")
        self.nb.select(self.tab_add)

    # --------------------
    # Search
    # --------------------
    def _on_search(self):
        q = self.var_search.get().strip()
        for it in self.search_tree.get_children():
            self.search_tree.delete(it)
        if not q:
            return
        kw = f"%{q}%"
        self.cursor.execute("""SELECT id, student_id, first_name, last_name, father_name, course, mode, duration, fee, fee_status, class_time, date_added
                               FROM students
                               WHERE student_id LIKE ? OR first_name LIKE ? OR last_name LIKE ? OR father_name LIKE ?
                               ORDER BY date_added DESC""", (kw, kw, kw, kw))
        rows = self.cursor.fetchall()
        for r in rows:
            dbid = r[0]
            sid = r[1] or ""
            name = f"{r[2] or ''} {r[3] or ''}".strip()
            father = r[4] or ""
            course = r[5] or ""
            mode = r[6] or ""
            duration = r[7] or ""
            fee = f"{int(r[8])}" if r[8] is not None and str(r[8]).strip() != "" else ""
            fee_status = r[9] or ""
            class_time = r[10] or ""
            date_added = (r[11] or "")[:19]
            self.search_tree.insert("", "end", iid=str(dbid), values=(sid, name, father, course, mode, duration, fee, fee_status, class_time, date_added))

    # --------------------
    # Utilities
    # --------------------
    def _reset_form(self):
        self.current_edit_dbid = None
        self.var_student_id.set(self._next_student_id())
        self.var_first_name.set("")
        self.var_father_name.set("")
        self.var_last_name.set("")
        self.var_course.set("")
        self.var_mode.set("")
        self.var_instructor.set("Mam Abida Javed")
        self.var_duration.set("")
        self.var_fee.set("")
        self.var_fee_status.set("")
        self.var_class_time.set("")

    def _on_refresh(self):
        self._load_students()
        self._update_dashboard()
        self.var_search.set("")
        for it in self.search_tree.get_children():
            self.search_tree.delete(it)

    def _export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        self.cursor.execute("""SELECT student_id, first_name, last_name, father_name, course, mode, instructor, duration, fee, fee_status, class_time, date_added
                               FROM students ORDER BY date_added DESC""")
        rows = self.cursor.fetchall()
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["Student ID", "First Name", "Last Name", "Father Name", "Course", "Mode", "Instructor", "Duration", "Fee", "Fee Status", "Class Time", "Date Added"])
                w.writerows(rows)
            messagebox.showinfo("Exported", f"Exported {len(rows)} rows to:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", f"Export failed: {e}")

    def _on_close(self):
        try:
            self.conn.close()
        except:
            pass
        self.root.destroy()


def main():
    root = tk.Tk()
    app = StudentManagementSystem(root)
    root.mainloop()


if __name__ == "__main__":
    main()
