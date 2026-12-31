class Student:
    def __init__(self, name, marks):
        self.name = name
        self.marks = list(marks)

    def average(self):
        return sum(self.marks) / len(self.marks) if self.marks else 0.0

print(Student("Aline", [60, 80, 70]).average())
