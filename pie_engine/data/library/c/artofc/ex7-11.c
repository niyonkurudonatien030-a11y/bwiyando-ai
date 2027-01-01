#include <stdio.h>
#define MAX 100

int ReadArray(int row[MAX])
{
    int value, size = 0;
    while (size < MAX && scanf("%d", &value) == 1 && value != 999)
        row[size++] = value;
    return size;
}

int CalcMax(const int row[], int size)
{
    int i, max = row[0];
    for (i = 1; i < size; ++i)
        if (row[i] > max)
            max = row[i];
    return max;
}

int main(void)
{
    int row[MAX], size;
    printf("Enter integers (999 ends): ");
    size = ReadArray(row);
    if (size == 0)
        puts("No values entered.");
    else
        printf("Maximum = %d\n", CalcMax(row, size));
    return 0;
}
