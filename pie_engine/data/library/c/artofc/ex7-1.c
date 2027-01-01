#include <stdio.h>

int main(void)
{
    double temperature[7];
    double sum = 0.0;
    int day;

    for (day = 0; day < 7; day++)
    {
        printf("Temperature for day %d: ", day);
        scanf("%lf", &temperature[day]);
        sum += temperature[day];
    }

    printf("Mean temperature = %.2f\n", sum / 7.0);
    return 0;
}
