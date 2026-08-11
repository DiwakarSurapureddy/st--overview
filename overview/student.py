from pymongo import MongoClient
import matplotlib.pyplot as plt

# MongoDB Connection
client = MongoClient("mongodb://localhost:27017/")
db = client["schoolDB"]
students_collection = db["students"]

# Data Structures
students = []   # List for storing student objects
attendance_stack = []  # Stack for undo attendance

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

    def mark_attendance(self, status):
        self.attendance.append(status)
        attendance_stack.append((self, status))  # push to stack

    def undo_attendance(self):
        if attendance_stack:
            student, status = attendance_stack.pop()
            student.attendance.pop()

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
        attendance_percentage = (self.attendance.count("Present") / len(self.attendance) * 100) if self.attendance else 0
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
        present = self.attendance.count("Present")
        absent = self.attendance.count("Absent")
        plt.figure(figsize=(8, 6))
        plt.pie([present, absent], labels=["Present", "Absent"], autopct="%1.1f%%")
        plt.title(f"Attendance Report for {self.name}")
        plt.show()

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
            s.attendance = record.get("attendance", [])
            students.append(s)
        print(f"✅ Loaded {len(students)} students from database")
    except Exception as e:
        print(f"❌ Error loading from database: {e}")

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
            subjects_list = ["DMGT", "ADS", "UHV", "JAVA", "IDS"]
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

menu()