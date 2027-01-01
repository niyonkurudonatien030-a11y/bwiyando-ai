#include <stdio.h>
#define DAYS 7

void ReadTemp(double t[], int n)
{
    int i;
    for (i = 0; i < n; ++i)
    {
        printf("Temperature for day %d: ", i);
        scanf("%lf", &t[i]);
    }
}

int Calculate(const double t[], int n, double limit, int found[])
{
    int i, count = 0;
    for (i = 0; i < n; ++i)
        if (t[i] > limit)
            found[count++] = i;

    return count;
}

void PrintDays(const int found[], int count)
{
    int i;
    for (i = 0; i < count; ++i)
        printf("day %d\n", found[i]);
}

int main(void)
{
    double t[DAYS], limit;
    int found[DAYS], count;

    ReadTemp(t, DAYS);
    printf("Temperature limit: ");
    scanf("%lf", &limit);

    count = Calculate(t, DAYS, limit, found);
    PrintDays(found, count);
    return 0;
}
