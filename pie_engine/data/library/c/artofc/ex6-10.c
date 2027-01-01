#include <stdio.h>

double exponentiation(double base, int exponent);

int main(void)
{
    double base;
    int exponent;

    printf("Enter base and integer exponent: ");
    if (scanf("%lf%d", &base, &exponent) != 2)
        return 1;
    if (base == 0.0 && exponent < 0)
    {
        printf("Undefined result.\n");
        return 1;
    }

    printf("Result = %.6g\n", exponentiation(base, exponent));
    return 0;
}

double exponentiation(double base, int exponent)
{
    double result = 1.0;
    int i;

    for (i = 0; i < (exponent < 0 ? -exponent : exponent); ++i)
        result *= base;

    return exponent < 0 ? 1.0 / result : result;
}
