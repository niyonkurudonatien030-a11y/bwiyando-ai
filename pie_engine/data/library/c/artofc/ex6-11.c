#include <stdio.h>
#include <stdlib.h>

int gcd(int number1, int number2);

int main(void)
{
    int a, b, c;

    printf("Enter three integers: ");
    if (scanf("%d%d%d", &a, &b, &c) != 3)
        return 1;
    printf("GCD = %d\n", gcd(a, gcd(b, c)));
    return 0;
}

int gcd(int number1, int number2)
{
    int r;
    number1 = abs(number1);
    number2 = abs(number2);

    while (number2 != 0)
    {
        r = number1 % number2;
        number1 = number2;
        number2 = r;
    }
    return number1;
}
