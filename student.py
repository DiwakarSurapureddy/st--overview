from pymongo import MongoClient
import matplotlib.pyplot as plt
from flask import Flask, render_template, request, jsonify
import os
from datetime import date, timedelta

# Flask App Setup
app = Flask(__name__, 
    template_folder=os.path.join(os.path.dirname(__file__), 'templates'),
    static_folder=os.path.join(os.path.dirname(__file__), 'static'))

# MongoDB Connection
client = MongoClient("mongodb://localhost:27017/")
db = client["schoolDB"]
students_collection = db["students"]

# Data Structures
students = []   # List for storing student objects
attendance_stack = []  # Stack for undo attendance

def normalize_attendance(attendance_list):
    normalized = []
    for item in attendance_list or []:
        if isinstance(item, dict):
            normalized.append(item)
        else:
            normalized.append({"date": None, "status": str(item)})
    return normalized

class Student:
    def __init__(self, name, roll):
        self.name = name
        self.roll = roll
        self.subjects = {}
        self.total = 0
        self.average = 0
        self.grade = None
        self.attendance = []

    def enter_marks(self, subject, marks):
        self.subjects[subject] = marks
        self.calculate_result()

    def calculate_result(self):
        self.total = sum(self.subjects.values())
        self.average = self.total / len(self.subjects) if self.subjects else 0
        if self.average >= 92:
            self.grade = "A+"
        elif self.average >= 80:
            self.grade = "A"
        elif self.average >= 65:
            self.grade = "B"
        elif self.average >= 40:
            self.grade = "C"
        else:
            self.grade = "F"

    def mark_attendance(self, status, entry_date=None):
        if entry_date is None:
            entry_date = date.today().isoformat()
        existing = next((a for a in self.attendance if a.get("date") == entry_date), None)
        if existing:
            existing["status"] = status
        else:
            self.attendance.append({"date": entry_date, "status": status})
        attendance_stack.append((self, entry_date))  # push to stack

    def undo_attendance(self):
        if attendance_stack:
            student, entry_date = attendance_stack.pop()
            for i in range(len(student.attendance) - 1, -1, -1):
                if student.attendance[i].get("date") == entry_date:
                    student.attendance.pop(i)
                    break

    def save_to_db(self):
        try:
            record = {
                "name": self.name,
                "roll": self.roll,
                "subjects": self.subjects,
                "total": self.total,
                "average": self.average,
                "grade": self.grade,
                "attendance": self.attendance
            }
            students_collection.update_one({"roll": self.roll}, {"$set": record}, upsert=True)
        except Exception as e:
            print(f"❌ Error saving to database: {e}")

    def view_report(self):
        attendance_percentage = (sum(1 for a in self.attendance if a.get("status") == "Present") / len(self.attendance) * 100) if self.attendance else 0
        print(f"\n{'='*50}")
        print(f"Name: {self.name}")
        print(f"ID (Roll): {self.roll}")
        print(f"No. of Subjects: {len(self.subjects)}")
        print(f"Marks: {self.subjects}")
        print(f"Total: {self.total}")
        print(f"Average: {self.average:.2f}")
        print(f"Grade: {self.grade}")
        print(f"Attendance: {self.attendance}")
        print(f"Attendance Percentage: {attendance_percentage:.2f}%")
        print(f"{'='*50}")

    def attendance_chart(self):
        present = sum(1 for a in self.attendance if a.get("status") == "Present")
        absent = sum(1 for a in self.attendance if a.get("status") == "Absent")
        plt.figure(figsize=(8, 6))
        plt.pie([present, absent], labels=["Present", "Absent"], autopct="%1.1f%%")
        plt.title(f"Attendance Report for {self.name}")
        plt.show()

    def weekly_attendance(self):
        today = date.today()
        days = [(today - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
        lookup = {a.get("date"): a.get("status") for a in self.attendance}
        entries = [{"date": d, "status": lookup.get(d)} for d in days]
        present = sum(1 for e in entries if e["status"] == "Present")
        marked = sum(1 for e in entries if e["status"] in ("Present", "Absent"))
        percentage = (present / marked * 100) if marked else 0
        return entries, percentage

def load_students_from_db():
    """Load all students from MongoDB"""
    try:
        records = students_collection.find()
        for record in records:
            s = Student(record["name"], record["roll"])
            s.subjects = record.get("subjects", {})
            s.total = record.get("total", 0)
            s.average = record.get("average", 0)
            s.grade = record.get("grade", None)
            s.attendance = normalize_attendance(record.get("attendance", []))
            students.append(s)
        print(f"✅ Loaded {len(students)} students from database")
    except Exception as e:
        print(f"❌ Error loading from database: {e}")

# Helpers for in-memory + database access
def find_student_in_memory(roll):
    for s in students:
        if s.roll == roll:
            return s
    return None

def load_student_from_db(roll):
    """Load a single student from MongoDB and add to memory if not present."""
    try:
        record = students_collection.find_one({"roll": roll})
        if not record:
            return None
        existing = find_student_in_memory(roll)
        if existing:
            return existing
        s = Student(record["name"], record["roll"])
        s.subjects = record.get("subjects", {})
        s.total = record.get("total", 0)
        s.average = record.get("average", 0)
        s.grade = record.get("grade", None)
        s.attendance = normalize_attendance(record.get("attendance", []))
        students.append(s)
        return s
    except Exception as e:
        print(f"âŒ Error loading student from database: {e}")
        return None

# Flask Routes
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/add-student')
def add_student_page():
    return render_template('add_student.html')

@app.route('/api/student/<roll>', methods=['GET'])
def get_student(roll):
    """Get student details by roll number"""
    s = find_student_in_memory(roll) or load_student_from_db(roll)
    if s:
        attendance_percentage = (sum(1 for a in s.attendance if a.get("status") == "Present") / len(s.attendance) * 100) if s.attendance else 0
        weekly_entries, weekly_percentage = s.weekly_attendance()
        return jsonify({
            "name": s.name,
            "roll": s.roll,
            "subjects": s.subjects,
            "total": s.total,
            "average": f"{s.average:.2f}",
            "grade": s.grade,
            "attendance_percentage": f"{attendance_percentage:.2f}",
            "weekly_attendance": weekly_entries,
            "weekly_percentage": f"{weekly_percentage:.2f}",
            "found": True
        })
    return jsonify({"found": False, "message": "Student not found"})

@app.route('/api/student', methods=['POST'])
def create_student():
    """Add a new student"""
    data = request.json
    name = data.get('name')
    roll = data.get('roll')
    
    if not name or not roll:
        return jsonify({"success": False, "message": "Name and Roll required"})
    
    # Check if student already exists
    if find_student_in_memory(roll) or students_collection.find_one({"roll": roll}):
        return jsonify({"success": False, "message": "Student with this roll number already exists"})
    
    s = Student(name, roll)
    students.append(s)
    s.save_to_db()
    return jsonify({"success": True, "message": "Student added successfully!"})

@app.route('/api/marks', methods=['POST'])
def enter_marks():
    """Enter marks for a student"""
    data = request.json
    roll = data.get('roll')
    subjects = data.get('subjects', {})
    
    s = find_student_in_memory(roll) or load_student_from_db(roll)
    if s:
        for subject, marks in subjects.items():
            if marks is None or marks == "":
                continue
            s.enter_marks(subject, int(marks))
        s.save_to_db()
        return jsonify({"success": True, "message": "Marks entered successfully!"})
    
    return jsonify({"success": False, "message": "Student not found"})

@app.route('/api/attendance', methods=['POST'])
def mark_attendance():
    """Mark attendance for a student"""
    data = request.json
    roll = data.get('roll')
    status = data.get('status')
    entry_date = data.get('date')
    
    s = find_student_in_memory(roll) or load_student_from_db(roll)
    if s:
        s.mark_attendance(status, entry_date)
        s.save_to_db()
        return jsonify({"success": True, "message": "Attendance marked!"})
    
    return jsonify({"success": False, "message": "Student not found"})

@app.route('/api/attendance/weekly/<roll>', methods=['GET'])
def get_weekly_attendance(roll):
    s = find_student_in_memory(roll) or load_student_from_db(roll)
    if s:
        weekly_entries, weekly_percentage = s.weekly_attendance()
        return jsonify({
            "found": True,
            "weekly_attendance": weekly_entries,
            "weekly_percentage": f"{weekly_percentage:.2f}"
        })
    return jsonify({"found": False, "message": "Student not found"})

@app.route('/api/all-students', methods=['GET'])
def get_all_students():
    """Get all students"""
    try:
        student_list = []
        for record in students_collection.find():
            student_list.append({
                "name": record.get("name"),
                "roll": record.get("roll"),
                "subjects": record.get("subjects", {}),
                "total": record.get("total", 0),
                "average": f"{record.get('average', 0):.2f}",
                "grade": record.get("grade")
            })
        return jsonify(student_list)
    except Exception as e:
        return jsonify({"success": False, "message": f"Database error: {e}"}), 500

# Menu-driven Interface
def menu():
    load_students_from_db()  # Load existing students at startup
    while True:
        print("\n--- Student Management System ---")
        print("1. Add Student")
        print("2. Enter Marks" )
        print("3. Calculate Result")
        print("4. Mark Attendance")
        print("5. Undo Attendance")
        print("6. View Student Report")
        print("7. View Attendance Pie Chart")
        print("8. Exit")

        choice = int(input("Enter choice: "))

        if choice == 1:
            name = input("Enter student name: ")
            roll = input("Enter roll number: ")
            s = Student(name, roll)
            students.append(s)
            s.save_to_db()  # Save to database
            print("✅ Student added successfully!")

        elif choice == 2:
            roll = input("Enter roll number: ")
            subjects_list = ["SUB1", "SUB2", "SUB3", "SUB4", "SUB5"]
            for s in students:
                if s.roll == roll:
                    for subject in subjects_list:
                        marks = int(input(f"Enter {subject} marks: "))
                        s.enter_marks(subject, marks)
                    s.save_to_db()
                    print("✅ Marks entered successfully!")

        elif choice == 3:
            roll = input("Enter roll number: ")
            for s in students:
                if s.roll == roll:
                    s.calculate_result()
                    s.save_to_db()
                    print("✅ Result calculated!")

        elif choice == 4:
            roll = input("Enter roll number: ")
            status = input("Enter attendance (Present/Absent): ")
            for s in students:
                if s.roll == roll:
                    s.mark_attendance(status)
                    s.save_to_db()
                    print("✅ Attendance marked!")

        elif choice == 5:
            if attendance_stack:
                student, status = attendance_stack[-1]
                student.undo_attendance()
                student.save_to_db()
                print("✅ Last attendance undone!")
            else:
                print("⚠️ No attendance to undo!")

        elif choice == 6:
            roll = input("Enter roll number: ")
            for s in students:
                if s.roll == roll:
                    s.view_report()

        elif choice == 7:
            roll = input("Enter roll number: ")
            for s in students:
                if s.roll == roll:
                    s.attendance_chart()

        elif choice == 8:
            print("👋 Exiting system...")
            break

def run_web_interface():
    """Run Flask web server"""
    load_students_from_db()
    print("\n🌐 Starting Web Server...")
    print("📍 Open http://localhost:5000 in your browser")
    print("📁 Templates folder:", os.path.join(os.path.dirname(__file__), 'templates'))
    app.run(debug=True, port=5000, use_reloader=False)

if __name__ == "__main__":
    print("\n--- Student Management System ---")
    print("1. CLI Interface (Menu)")
    print("2. Web Interface (Browser)")
    choice = input("Choose interface (1/2): ")
    
    if choice == "1":
        menu()
    else:
        run_web_interface()
