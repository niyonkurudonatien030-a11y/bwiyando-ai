#include <stdio.h>

void read(int *a, int *b)
{
    printf("Enter 2 numbers: ");
    scanf("%d%d", a, b);
}

void swap(int *a, int *b)
{
    int temp = *a;
    *a = *b;
    *b = temp;
}

void printValues(int a, int b)
{
    printf("First = %d, second = %d\n", a, b);
}

int main(void)
{
    int number1, number2;

    read(&number1, &number2);
    printValues(number1, number2);
    swap(&number1, &number2);
    printValues(number1, number2);
    return 0;
}
