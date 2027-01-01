#include <stdio.h>
#define MAX 100

int ReadArray(int row[MAX])
{
    int value, size = 0;
    while (size < MAX && scanf("%d", &value) == 1 && value != 999)
        row[size++] = value;
    return size;
}

double CalcMean(const int row[], int size)
{
    int i;
    long sum = 0;
    if (size == 0)
        return 0.0;
    for (i = 0; i < size; ++i)
        sum += row[i];
    return (double)sum / size;
}

int main(void)
{
    int row[MAX], size;
    printf("Enter integers (999 ends): ");
    size = ReadArray(row);
    if (size == 0)
        puts("No values entered.");
    else
        printf("Mean = %.2f\n", CalcMean(row, size));
    return 0;
}
