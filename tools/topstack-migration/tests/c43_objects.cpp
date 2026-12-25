// V78: objects with methods kept in a vector, a static member, a getter that gives a string back
#include <iostream>
#include <string>
#include <vector>
class Account { private: std::string owner; double balance; static int count; public: Account(const std::string& o, double b) : owner(o), balance(b) { count++; } void deposit(double a) { if (a > 0) balance += a; } bool withdraw(double a) { if (a > balance) return false; balance -= a; return true; } double getBalance() const { return balance; } const std::string& getOwner() const { return owner; } static int getCount() { return count; } };
int Account::count = 0;
int main() { std::vector<Account> v; v.push_back(Account("Ann", 100)); v.push_back(Account("Bob", 50)); v[0].deposit(20); if (!v[1].withdraw(80)) std::cout << "no\n"; for (const auto& a : v) std::cout << a.getOwner() << " " << a.getBalance() << "\n"; std::cout << Account::getCount() << std::endl; }
