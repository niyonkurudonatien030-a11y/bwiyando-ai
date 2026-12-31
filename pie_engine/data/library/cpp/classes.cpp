#include <iostream>
#include <string>

class Account {
public:
    Account(std::string owner, double start) : owner_(std::move(owner)), balance_(start) {}
    ~Account() { std::cout << "closing " << owner_ << '\n'; }
    void deposit(double amount) { if (amount > 0) balance_ += amount; }
    double balance() const { return balance_; }
private:
    std::string owner_;
    double balance_;
};

int main() {
    Account a("Aline", 100);
    a.deposit(50);
    std::cout << a.balance() << '\n';
}
