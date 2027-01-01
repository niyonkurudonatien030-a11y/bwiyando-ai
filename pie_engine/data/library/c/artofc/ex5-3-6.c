#include <stdio.h>

int main(void)
{
    double x;

    do
    {
        printf("Enter a value in [-2, 4.5): ");
        scanf("%lf", &x);
    } while (x < -2.0 || x >= 4.5);

    printf("Accepted: %.2f\n", x);
    return 0;
}
