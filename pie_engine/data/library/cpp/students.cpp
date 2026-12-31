#include <algorithm>
#include <iostream>
#include <string>
#include <vector>

struct Student {
    std::string name;
    int mark;
};

class Register {
public:
    void add(const std::string &name, int mark) { students_.push_back({name, mark}); }
    bool remove(const std::string &name) {
        auto old = students_.size();
        students_.erase(std::remove_if(students_.begin(), students_.end(),
                        [&](const Student &s) { return s.name == name; }), students_.end());
        return students_.size() != old;
    }
    double average() const {
        double total = 0;
        for (const auto &s : students_) total += s.mark;
        return students_.empty() ? 0 : total / students_.size();
    }
    void print() const {
        for (const auto &s : students_) std::cout << s.name << ": " << s.mark << '\n';
    }
private:
    std::vector<Student> students_;
};

int main() {
    Register r;
    r.add("Aline", 80);
    r.add("Eric", 60);
    r.print();
    std::cout << "Average: " << r.average() << '\n';
    r.remove("Eric");
    r.print();
}
