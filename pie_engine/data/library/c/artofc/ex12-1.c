#include <stdio.h>

enum t_month
{
    Jan,
    Feb,
    Mar,
    Apr,
    May,
    Jun,
    Jul,
    Aug,
    Sep,
    Oct,
    Nov,
    Dec
};

enum t_month lastMonth(enum t_month month)
{
    if (month == Jan)
        return Dec;
    return (enum t_month)(month - 1);
}

void printMonth(enum t_month month)
{
    const char *names[] = {"January", "February", "March",     "April",   "May",      "June",
                           "July",    "August",   "September", "October", "November", "December"};
    printf("%s", names[month]);
}

int main(void)
{
    enum t_month month;

    printf("Current month | Previous month\n");
    for (month = Jan; month <= Dec; month++)
    {
        printMonth(month);
        printf(" | ");
        printMonth(lastMonth(month));
        printf("\n");
    }
    return 0;
}
