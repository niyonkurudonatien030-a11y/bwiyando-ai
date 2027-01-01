#include <stdio.h>

int main(void)
{
    double temperature[7];
    int day;

    for (day = 0; day < 7; day++)
    {
        printf("Temperature for day %d: ", day);
        scanf("%lf", &temperature[day]);
    }

    printf("Days warmer than 10 C:\n");
    for (day = 0; day < 7; day++)
    {
        if (temperature[day] > 10.0)
            printf("day %d\n", day);
    }

    return 0;
}
