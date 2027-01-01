#include <stdio.h>

int main(void)
{
    int i;
    double value;
    double minimum;
    double maximum;

    printf("Enter number 1: ");
    if (scanf("%lf", &value) != 1)
        return 1;
    minimum = value;
    maximum = value;

    for (i = 2; i <= 10; i++)
    {
        printf("Enter number %d: ", i);
        if (scanf("%lf", &value) != 1)
            return 1;
        if (value < minimum)
            minimum = value;
        if (value > maximum)
            maximum = value;
    }

    printf("Minimum = %.2f\n", minimum);
    printf("Maximum = %.2f\n", maximum);
    return 0;
}
