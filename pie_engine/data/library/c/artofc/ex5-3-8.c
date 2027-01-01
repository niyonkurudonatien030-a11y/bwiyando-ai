#include <stdio.h>

int main(void)
{
    int i;
    double value;
    double sum = 0.0;

    for (i = 1; i <= 10; i++)
    {
        printf("Number %d: ", i);
        if (scanf("%lf", &value) != 1)
        {
            printf("Invalid input.\n");
            return 1;
        }
        sum += value;
    }

    printf("Mean = %.2f\n", sum / 10.0);
    return 0;
}
