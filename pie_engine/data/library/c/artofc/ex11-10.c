#include <stdio.h>

int add(int a, int b)
{
    return a + b;
}
int subtract(int a, int b)
{
    return a - b;
}
int multiply(int a, int b)
{
    return a * b;
}
int divide_int(int a, int b)
{
    return a / b;
}

int Choose(int divisor)
{
    int choice;
    do
    {
        printf("0 addition, 1 subtraction, 2 multiplication, 3 division: ");
        if (scanf("%d", &choice) != 1)
            return 0;
    } while (choice < 0 || choice > 3 || (choice == 3 && divisor == 0));
    return choice;
}

int main(void)
{
    int a, b, choice;
    int (*operations[4])(int, int) = {add, subtract, multiply, divide_int};

    printf("Enter two integers: ");
    if (scanf("%d%d", &a, &b) != 2)
        return 1;
    choice = Choose(b);
    printf("The result of this operation is: %d\n", operations[choice](a, b));
    return 0;
}
