#include <math.h>
#include <stdio.h>

int main(void)
{
    double a, b, c, d;

    printf("Enter the coefficients a b c: ");
    if (scanf("%lf%lf%lf", &a, &b, &c) != 3)
        return 1;

    if (a == 0.0)
    { /* not a quadratic equation */
        if (b != 0.0)
            printf("one solution: %g\n", -c / b);
        else if (c != 0.0)
            printf("no solutions (inconsistent equation)\n");
        else
            printf("identity\n");
    }
    else
    {
        d = b * b - 4.0 * a * c; /* discriminant */
        if (d > 0.0)
            printf("two real roots: %g and %g\n", (-b - sqrt(d)) / (2.0 * a),
                   (-b + sqrt(d)) / (2.0 * a));
        else if (d == 0.0)
            printf("double real root: %g\n", -b / (2.0 * a));
        else
            printf("no real roots\n");
    }
    return 0;
}
