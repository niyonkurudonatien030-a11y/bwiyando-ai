#include <math.h>
#include <stdio.h>

int main(void)
{
    double degrees;
    double radians;

    printf("Angle in degrees: ");
    scanf("%lf", &degrees);
    radians = degrees * 3.141592653589793 / 180.0;
    printf("sin(%.1f) = %.4f\n", degrees, sin(radians));

    return 0;
}
