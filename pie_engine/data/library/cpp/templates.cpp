#include <iostream>
#include <stdexcept>
#include <vector>

template <typename T>
T largest(const std::vector<T> &values) {
    if (values.empty()) throw std::invalid_argument("empty list");
    T best = values.front();
    for (const T &v : values)
        if (v > best) best = v;
    return best;
}

int main() {
    std::cout << largest<int>({1, 9, 3}) << '\n';
    try {
        largest<double>({});
    } catch (const std::invalid_argument &e) {
        std::cout << e.what() << '\n';
    }
}
