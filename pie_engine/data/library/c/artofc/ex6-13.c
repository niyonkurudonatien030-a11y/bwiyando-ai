#include <stdio.h>

void hello(void)
{
    puts("Welcome, this program will ask you to solve 5 sums.");
}

void sum(void)
{
    int a, b, answer;
    printf("Enter two numbers below 100: ");
    if (scanf("%d%d", &a, &b) != 2)
        return;
    printf("What is the sum of %d and %d? ", a, b);
    if (scanf("%d", &answer) != 1)
        return;
    printf("According to you, the sum is %d. That is %s.\n", answer,
           answer == a + b ? "correct" : "not correct");
}

void goodbye(void)
{
    puts("Thanks for your cooperation.");
}

int main(void)
{
    int i;

    hello();
    for (i = 0; i < 5; ++i)
        sum();

    goodbye();
    return 0;
}
