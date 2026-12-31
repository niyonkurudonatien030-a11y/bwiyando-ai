def grade(mark):
    if mark >= 80:
        return "A"
    elif mark >= 60:
        return "B"
    elif mark >= 50:
        return "C"
    return "Fail"

mark = int(input("Mark: "))
print("Grade:", grade(mark))
