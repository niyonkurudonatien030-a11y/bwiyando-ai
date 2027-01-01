#include <stdio.h>

int main(void)
{
    double base;
    double result = 1.0;
    int exponent;
    int i;

    printf("Enter base and exponent: ");
    if (scanf("%lf%d", &base, &exponent) != 2 || exponent < 0)
    {
        printf("Invalid input.\n");
        return 1;
    }

    for (i = 0; i < exponent; i++)
    {
        result *= base;
    }

    printf("Result = %.6g\n", result);
    return 0;
}
