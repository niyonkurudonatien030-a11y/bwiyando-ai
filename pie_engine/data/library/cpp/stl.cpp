#include <algorithm>
#include <iostream>
#include <map>
#include <string>
#include <vector>

int main() {
    std::vector<int> v{3, 1, 2};
    std::sort(v.begin(), v.end());
    for (int x : v) std::cout << x << ' ';
    std::cout << '\n';
    std::map<std::string, int> ages{{"Eric", 22}, {"Aline", 20}};
    for (const auto &[name, age] : ages)
        std::cout << name << ' ' << age << '\n';
}
