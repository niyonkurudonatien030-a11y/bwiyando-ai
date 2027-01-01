#include <stdio.h>

int main(void)
{
    long euros, cents, total;
    const int d[] = {50000, 20000, 10000, 5000, 2000, 1000, 500, 200, 100, 50, 20, 10, 5, 2, 1};
    const char *name[] = {"500 euro", "200 euro", "100 euro", "50 euro", "20 euro",
                          "10 euro",  "5 euro",   "2 euro",   "1 euro",  "50 cent",
                          "20 cent",  "10 cent",  "5 cent",   "2 cent",  "1 cent"};
    int i;

    printf("Enter euros and cents: ");
    if (scanf("%ld%ld", &euros, &cents) != 2 || euros < 0 || cents < 0 || cents > 99)
        return 1;

    total = euros * 100 + cents;
    for (i = 0; i < 15; ++i)
    {
        long count = total / d[i];
        if (count > 0)
            printf("%s: %ld\n", name[i], count);
        total %= d[i];
    }
    return 0;
}
