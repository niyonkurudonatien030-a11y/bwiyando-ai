#include <stdio.h>
#define MAX 10

void read_dimension(int *n)
{
    do
    {
        printf("Matrix dimension (1-10): ");
        scanf("%d", n);
    } while (*n < 1 || *n > MAX);
}

void read_matrix(int a[MAX][MAX], int n)
{
    int i, j;
    for (i = 0; i < n; ++i)
        for (j = 0; j < n; ++j)
            scanf("%d", &a[i][j]);
}

void transpose(const int a[MAX][MAX], int t[MAX][MAX], int n)
{
    int i, j;
    for (i = 0; i < n; ++i)
        for (j = 0; j < n; ++j)
            t[j][i] = a[i][j];
}

void print_matrix(const int a[MAX][MAX], int n)
{
    int i, j;
    for (i = 0; i < n; ++i)
    {
        for (j = 0; j < n; ++j)
            printf("%4d", a[i][j]);
        putchar('\n');
    }
}

int main(void)
{
    int a[MAX][MAX], t[MAX][MAX], n;
    read_dimension(&n);
    printf("Enter matrix values:\n");
    read_matrix(a, n);
    transpose(a, t, n);
    printf("Original:\n");
    print_matrix(a, n);
    printf("Transpose:\n");
    print_matrix(t, n);
    return 0;
}
