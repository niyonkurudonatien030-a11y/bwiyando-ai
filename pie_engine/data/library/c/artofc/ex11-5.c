#include <stdio.h>
#define DAYS 7

int main(void)
{
    const char *dayName[DAYS] = {"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"};
    double t[2][DAYS];
    int row, d, minIndex[2], maxIndex[2];

    for (row = 0; row < 2; ++row)
    {
        for (d = 0; d < DAYS; ++d)
        {

            printf("%s %s temperature: ", dayName[d], row == 0 ? "day" : "night");
            scanf("%lf", &t[row][d]);
        }
    }

    for (row = 0; row < 2; ++row)
    {
        minIndex[row] = maxIndex[row] = 0;
        for (d = 1; d < DAYS; ++d)
        {
            if (t[row][d] < t[row][minIndex[row]])
                minIndex[row] = d;
            if (t[row][d] > t[row][maxIndex[row]])
                maxIndex[row] = d;
        }
    }

    for (row = 0; row < 2; ++row)
    {
        printf("%s min: %s = %.1f\n", row == 0 ? "Day" : "Night", dayName[minIndex[row]],
               t[row][minIndex[row]]);
        printf("%s max: %s = %.1f\n", row == 0 ? "Day" : "Night",

               dayName[maxIndex[row]], t[row][maxIndex[row]]);
    }
    return 0;
}
