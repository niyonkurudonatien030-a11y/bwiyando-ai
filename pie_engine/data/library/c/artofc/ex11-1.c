#include <stdio.h>

void readValues(double *a, double *b, double *c)
{
    printf("Enter three values: ");
    scanf("%lf%lf%lf", a, b, c);
}

int main(void)
{
    double first, second, third;

    readValues(&first, &second, &third);
    printf("%.2f %.2f %.2f\n", first, second, third);
    return 0;
}
