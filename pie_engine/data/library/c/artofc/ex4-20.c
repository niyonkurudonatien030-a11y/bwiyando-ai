#include <stdio.h>

int main(void)
{
    int n, hundreds, tens, units, reversed;

    printf("Enter a three-digit integer: ");
    if (scanf("%d", &n) != 1 || n < 100 || n > 999)
        return 1;

    hundreds = n / 100;
    tens = (n / 10) % 10;
    units = n % 10;
    reversed = units * 100 + tens * 10 + hundreds;

    printf("Reversed number = %03d\n", reversed);
    return 0;
}
