#include <math.h>
#include <stdio.h>

int main(void)
{
    double a;
    double b;
    double c;
    double angle;

    printf("Enter perpendicular sides a and b: ");
    scanf("%lf%lf", &a, &b);

    if (a <= 0.0 || b <= 0.0)
    {
        printf("Sides must be positive.\n");
        return 1;
    }

    c = sqrt(a * a + b * b);

    angle = atan2(b, a) * 180.0 / 3.141592653589793;
    printf("Hypotenuse = %.2f; angle = %.0f degrees\n", c, angle);
    return 0;
}
