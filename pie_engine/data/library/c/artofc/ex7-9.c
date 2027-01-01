#include <stdio.h>
#define MAX 100

int ReadArray(int row[MAX])
{
    int value, size = 0;
    printf("Enter integers (999 ends): ");
    while (size < MAX && scanf("%d", &value) == 1 && value != 999)
        row[size++] = value;
    return size;
}

void PrintArray(const int row[MAX], int size)
{
    int i;
    for (i = 0; i < size; ++i)
        printf("%d ", row[i]);
    putchar('\n');
}

int main(void)
{
    int row[MAX];
    int size = ReadArray(row);
    PrintArray(row, size);
    return 0;
}
