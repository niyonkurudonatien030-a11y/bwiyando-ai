#include <stdio.h>

int main(void)
{
    int day, month, year;
    int bday, bmonth, byear;
    int months;

    printf("Enter the current date (d m yyyy): ");
    if (scanf("%d%d%d", &day, &month, &year) != 3)
        return 1;
    printf("Enter your birth date (d m yyyy): ");
    if (scanf("%d%d%d", &bday, &bmonth, &byear) != 3)
        return 1;

    /* total completed months between the two dates */
    months = (year - byear) * 12 + (month - bmonth);
    if (day < bday)
        months--; /* the current month is not complete yet */

    if (months < 0)
    {
        printf("The birth date lies in the future.\n");
        return 1;
    }
    printf("Your age is: %d years and %d months\n", months / 12, months % 12);
    return 0;
}
