#include <stdio.h>

double calculateY(double x)
{
    return 2.0 * x * x + 2.0 * x - 3.0;
}

int main(void)
{
    double x;

    printf("   x       y\n");
    for (x = -5.0; x <= 5.0; x += 0.5)
        printf("%5.1f   %7.2f\n", x, calculateY(x));

    return 0;
}
