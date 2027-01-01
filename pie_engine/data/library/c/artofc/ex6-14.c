#include <stdio.h>

int isLeapYear(int year)
{
    return (year % 400 == 0) || (year % 4 == 0 && year % 100 != 0);
}

int numberOfDays(int month, int year)
{
    const int days[] = {0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    if (month < 1 || month > 12)
        return 0;
    if (month == 2 && isLeapYear(year))
        return 29;
    return days[month];
}

int main(void)
{
    int month, year, days;
    printf("Enter month and year: ");
    if (scanf("%d%d", &month, &year) != 2)
        return 1;
    days = numberOfDays(month, year);
    if (days == 0)
        printf("Invalid month.\n");
    else
        printf("Month %d of %d has %d days\n", month, year, days);
    return 0;
}
