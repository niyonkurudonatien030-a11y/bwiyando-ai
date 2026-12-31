const students = [{ name: "Aline", mark: 80 }, { name: "Eric", mark: 45 }];
const passed = students.filter((s) => s.mark >= 50).map((s) => s.name);
const total = students.reduce((sum, s) => sum + s.mark, 0);
console.log(passed.join(", "), total);
