#include <stdio.h>

int main(void)
{
    int J, a, b, c, d, e, f, g, h, i, k, l, m, month, day;
    const char *months[] = {"",        "January",  "February", "March",  "April",
                            "May",     "June",     "July",     "August", "September",
                            "October", "November", "December"};

    printf("Enter Gregorian year (1583 or later): ");
    if (scanf("%d", &J) != 1 || J < 1583)
        return 1;

    a = J % 19;
    b = J / 100;
    c = J % 100;
    d = b / 4;
    e = b % 4;
    f = (b + 8) / 25;

    g = (b - f + 1) / 3;
    h = (19 * a + b - d - g + 15) % 30;
    i = c / 4;
    k = c % 4;
    l = (32 + 2 * e + 2 * i - h - k) % 7;
    m = (a + 11 * h + 22 * l) / 451;
    month = (h + l - 7 * m + 114) / 31;
    day = 1 + (h + l - 7 * m + 114) % 31;

    printf("Easter: %s %d, %d\n", months[month], day, J);
    return 0;
}
