#include <stdio.h>

#define PI 3.141592653589793

int main(void)
{

    double radius, area;

    printf("Enter radius: ");
    if (scanf("%lf", &radius) != 1 || radius < 0.0)
    {
        printf("Invalid radius.\n");
        return 1;
    }

    area = PI * radius * radius;
    printf("Area = %.4f\n", area);
    return 0;
}
