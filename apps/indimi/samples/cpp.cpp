#include <iostream>

int main() {
    int total = 0;
    std::cout << "Muraho!\n";
    for (int n = 1; n <= 5; ++n) {
        int square = n * n;
        std::cout << square << '\n';
        total += square;
    }
    std::cout << "Sum: " << total << '\n';
}
