#include <stdio.h>
#define SIZE 12
#define COLUMNS 3

int main(void)
{
    int a[SIZE], i, rowSum = 0;

    printf("Enter %d integers: ", SIZE);
    for (i = 0; i < SIZE; ++i)
        scanf("%d", &a[i]);

    for (i = 0; i < SIZE; ++i)
    {
        printf("%5d", a[i]);
        rowSum += a[i];
        if ((i + 1) % COLUMNS == 0)
        {
            printf(" | sum = %d\n", rowSum);
            rowSum = 0;
        }
    }
    return 0;
}
