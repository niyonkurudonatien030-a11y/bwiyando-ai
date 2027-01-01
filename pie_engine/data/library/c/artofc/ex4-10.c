#include <stdio.h>

int main(void)
{
    long total, days, hours, minutes, seconds;

    printf("Enter number of seconds: ");
    if (scanf("%ld", &total) != 1 || total < 0)
        return 1;

    days = total / 86400;
    total %= 86400;
    hours = total / 3600;
    total %= 3600;
    minutes = total / 60;
    seconds = total % 60;

    printf("%ld day(s), %ld hour(s), %ld minute(s), %ld second(s)\n", days, hours, minutes,
           seconds);
    return 0;
}
