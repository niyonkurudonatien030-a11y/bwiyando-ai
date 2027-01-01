#include <stdio.h>

int main(void)
{
    int h1, m1, s1, h2, m2, s2;
    long start, end, diff;

    printf("Enter the start time (h m s): ");
    if (scanf("%d%d%d", &h1, &m1, &s1) != 3)
        return 1;
    printf("Enter the end time (h m s): ");
    if (scanf("%d%d%d", &h2, &m2, &s2) != 3)
        return 1;

    start = h1 * 3600L + m1 * 60L + s1;
    end = h2 * 3600L + m2 * 60L + s2;

    diff = end - start;
    if (diff < 0)
        diff += 24L * 3600L; /* start was on the previous day */

    printf("Time difference: %ld hours %ld minutes %ld seconds\n", diff / 3600, (diff % 3600) / 60,
           diff % 60);
    return 0;
}
