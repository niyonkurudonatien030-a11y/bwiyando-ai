#include <stdio.h>

enum t_month
{
    Jan = 1,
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

void readDay(int *day, int *month)
{
    printf("Enter day and month: ");
    scanf("%d%d", day, month);
}

int daysInMonth(int month)
{
    switch (month)
    {
    case Apr:
    case Jun:
    case Sep:
    case Nov:
        return 30;
    case Feb:
        return 28;
    default:
        return 31;
    }
}

void nextDay(int *day, int *month)
{
    if (*day < daysInMonth(*month))
    {
        (*day)++;
    }
    else
    {
        *day = 1;
        *month = (*month == Dec) ? Jan : *month + 1;
    }
}

int main(void)
{
    int day, month;

    readDay(&day, &month);
    nextDay(&day, &month);
    printf("Next day: %d/%d\n", day, month);
    return 0;
}
