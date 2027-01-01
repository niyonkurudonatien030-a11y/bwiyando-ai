#include <stdio.h>
#define N 10

void fillMatrix(int a[N][N])
{
    int r, c;
    for (r = 0; r < N; r++)
        for (c = 0; c < N; c++)
            a[r][c] = (r + 1) * (c + 1);
}

void printMatrix(int a[N][N])
{
    int r, c;
    for (r = 0; r < N; r++)
    {
        for (c = 0; c < N; c++)
            printf("%4d", a[r][c]);
        printf("\n");
    }
}

int main(void)
{
    int matrix[N][N];
    fillMatrix(matrix);
    printMatrix(matrix);
    return 0;
}
