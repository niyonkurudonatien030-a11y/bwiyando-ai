#include <stdio.h>
#define N 10

int main(void)
{
    int a[N][N], i, j, minR = 0, minC = 0, maxR = 0, maxC = 0, temp;

    for (i = 0; i < N; ++i)
        for (j = 0; j < N; ++j)
            scanf("%d", &a[i][j]);

    for (i = 0; i < N; ++i)
        for (j = 0; j < N; ++j)
        {
            if (a[i][j] < a[minR][minC])
            {
                minR = i;
                minC = j;
            }
            if (a[i][j] > a[maxR][maxC])
            {
                maxR = i;
                maxC = j;
            }
        }

    temp = a[minR][minC];
    a[minR][minC] = a[maxR][maxC];
    a[maxR][maxC] = temp;

    for (i = 0; i < N; ++i)
    {
        for (j = 0; j < N; ++j)
            printf("%5d", a[i][j]);
        putchar('\n');
    }
    return 0;
}
