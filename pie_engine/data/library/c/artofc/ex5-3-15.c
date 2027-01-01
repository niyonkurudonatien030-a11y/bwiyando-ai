#include <stdio.h>

int main(void)
{
    int a;
    int b;

    printf("Enter 2 positive integers: ");
    if (scanf("%d%d", &a, &b) != 2 || a <= 0 || b <= 0)
    {
        printf("Both values must be positive integers.\n");
        return 1;
    }

    while (a != b)
    {
        printf("%5d %8d\n", a, b);
        if (a > b)
        {
            a -= b;
        }
        else
        {
            b -= a;
        }
    }

    printf("%5d %8d\n", a, b);
    printf("The gcd equals %d.\n", a);
    return 0;
}
