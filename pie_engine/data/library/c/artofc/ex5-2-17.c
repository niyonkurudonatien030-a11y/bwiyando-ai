#include <stdio.h>

int main(void)
{
    int day, month, year;
    long factor;
    int weekday;
    const char *names[7] = {"Saturday",  "Sunday",   "Monday", "Tuesday",
                            "Wednesday", "Thursday", "Friday"};

    printf("Enter a date (d m yyyy): ");
    if (scanf("%d%d%d", &day, &month, &year) != 3 || month < 1 || month > 12 || day < 1 ||
        day > 31 || year < 1)
        return 1;

    if (month <= 2)
    { /* valid for January and February */
        factor = 365L * year + day + 31L * (month - 1) + (year - 1) / 4 -
                 (((year - 1) / 100 + 1) * 3) / 4;
    }
    else
    { /* valid for March till December */
        factor = 365L * year + day + 31L * (month - 1) - (long)(0.4 * month + 2.3) + year / 4 -
                 ((year / 100 + 1) * 3) / 4;
    }

    weekday = (int)(factor - (factor / 7) * 7); /* 0 = Saturday */
    printf("%d/%d/%d is a %s\n", day, month, year, names[weekday]);
    return 0;
}
