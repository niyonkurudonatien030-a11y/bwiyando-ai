#include <stdio.h>
#include <stdlib.h>

long date_factor(int day, int month, int year)
{
    /* Gregorian date converted to a monotonically increasing day number. */
    int y = year, m = month;
    long era, yoe, doy, doe;
    y -= (m <= 2);

    era = y / 400;
    yoe = y - era * 400;
    doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + day - 1;
    doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097L + doe;
}

int main(void)
{
    int d1, m1, y1, d2, m2, y2;
    long a, b;

    printf("Enter first date (day month year): ");
    if (scanf("%d%d%d", &d1, &m1, &y1) != 3)
        return 1;
    printf("Enter second date (day month year): ");
    if (scanf("%d%d%d", &d2, &m2, &y2) != 3)
        return 1;

    a = date_factor(d1, m1, y1);
    b = date_factor(d2, m2, y2);
    printf("Days between dates = %ld\n", labs(a - b));
    return 0;
}
