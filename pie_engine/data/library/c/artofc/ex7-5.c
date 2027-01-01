#include <stdio.h>
#define SIZE 12
#define COLUMNS 3

void ReadArray(int a[], int n)
{
    int i;
    for (i = 0; i < n; ++i)
    {
        printf("Value %d: ", i + 1);
        scanf("%d", &a[i]);
    }
}

void PrintMatrix(const int a[], int size, int columns)
{
    int i;

    for (i = 0; i < size; ++i)
    {
        printf("%5d", a[i]);
        if ((i + 1) % columns == 0)
            putchar('\n');
    }
}

int main(void)
{
    int a[SIZE];
    ReadArray(a, SIZE);
    PrintMatrix(a, SIZE, COLUMNS);
    return 0;
}
