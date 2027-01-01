#include <stdio.h>

int main(void)
{
    int amount;
    int hundreds, fifties, twenties, fives, ones;

    printf("Enter an amount (0-200): ");
    scanf("%d", &amount);
    if (amount < 0 || amount > 200)
    {
        printf("Amount out of range.\n");
        return 1;
    }

    hundreds = amount / 100;
    amount %= 100;
    fifties = amount / 50;
    amount %= 50;
    twenties = amount / 20;
    amount %= 20;
    fives = amount / 5;
    amount %= 5;
    ones = amount;

    printf("100: %d\n50: %d\n20: %d\n5: %d\n1: %d\n", hundreds, fifties, twenties, fives, ones);
    return 0;
}
