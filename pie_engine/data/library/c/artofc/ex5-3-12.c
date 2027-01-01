#include <stdio.h>

int main(void)
{
    double base;
    double result = 1.0;
    int exponent;
    int count;
    int i;

    printf("Enter base and integer exponent: ");
    if (scanf("%lf%d", &base, &exponent) != 2)
    {
        printf("Invalid input.\n");
        return 1;
    }
    if (base == 0.0 && exponent < 0)
    {
        printf("Zero cannot have a negative exponent.\n");
        return 1;
    }

    count = (exponent < 0) ? -exponent : exponent;
    for (i = 0; i < count; i++)
    {

        result *= base;
    }
    if (exponent < 0)
    {
        result = 1.0 / result;
    }

    printf("Result = %.6g\n", result);
    return 0;
}
