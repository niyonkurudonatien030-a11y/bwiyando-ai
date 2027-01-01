#include <math.h>
#include <stdio.h>

int main(void)
{
    double x;

    printf("Enter a non-negative number: ");
    scanf("%lf", &x);

    if (x < 0.0)
        printf("Invalid input\n");
    else
        printf("Square root = %.3f\n", sqrt(x));

    return 0;
}
