#include <stdio.h>

int main(void)
{
    int i;
    int minPosition = 1;
    int maxPosition = 1;
    double value;
    double minimum;
    double maximum;

    printf("Enter 10 numbers: ");
    if (scanf("%lf", &value) != 1)
        return 1;
    minimum = value;
    maximum = value;

    for (i = 2; i <= 10; i++)
    {
        if (scanf("%lf", &value) != 1)
            return 1;
        if (value < minimum)
        {
            minimum = value;
            minPosition = i;
        }
        if (value > maximum)
        {
            maximum = value;
            maxPosition = i;
        }
    }

    printf("maximum: %.2f at place %d\n", maximum, maxPosition);
    printf("minimum: %.2f at place %d\n", minimum, minPosition);
    return 0;
}
