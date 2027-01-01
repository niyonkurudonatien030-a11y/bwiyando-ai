#include <stdio.h>
#define ROWS 4
#define COLS 3

int main(void)
{
    int a[ROWS][COLS], r, c, sum;

    for (r = 0; r < ROWS; ++r)
        for (c = 0; c < COLS; ++c)
        {
            printf("a[%d][%d]: ", r, c);
            scanf("%d", &a[r][c]);
        }

    for (r = 0; r < ROWS; ++r)
    {
        sum = 0;
        for (c = 0; c < COLS; ++c)
        {
            printf("%5d", a[r][c]);
            sum += a[r][c];
        }
        printf(" | %d\n", sum);
    }

    printf("Column sums:");
    for (c = 0; c < COLS; ++c)
    {
        sum = 0;
        for (r = 0; r < ROWS; ++r)
            sum += a[r][c];
        printf("%5d", sum);
    }
    putchar('\n');
    return 0;
}
