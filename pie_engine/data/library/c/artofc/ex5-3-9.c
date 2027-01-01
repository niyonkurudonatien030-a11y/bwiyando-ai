#include <stdio.h>

int main(void)
{
    int value;
    int count = 0;
    long sum = 0;

    printf("Enter integers (999 ends): ");
    while (scanf("%d", &value) == 1 && value != 999)
    {
        sum += value;

        count++;
    }

    if (count == 0)
    {
        printf("No numbers to average.\n");
    }
    else
    {
        printf("Mean = %.2f\n", (double)sum / count);
    }
    return 0;
}
