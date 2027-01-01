#include <stdio.h>

void Read(int *number, int *limit)
{
    printf("Enter number for multiplication table: ");
    scanf("%d", number);
    printf("Enter limit: ");
    scanf("%d", limit);
}

void CalcPrint(int number, int limit, int *evenSum, int *oddSum)
{
    int product;
    *evenSum = *oddSum = 0;
    for (product = number; product <= limit; product += number)
    {
        printf("%d\n", product);
        if (product % 2 == 0)
            *evenSum += product;
        else
            *oddSum += product;
    }
}

int main(void)
{

    int number, limit, evenSum, oddSum;
    do
    {
        Read(&number, &limit);
        if (number == 0 && limit == 0)
            break;
        if (number <= 0 || limit < 0)
        {
            puts("Use a positive number and non-negative limit.");
            continue;
        }
        CalcPrint(number, limit, &evenSum, &oddSum);
        printf("Sum of even numbers = %d\n", evenSum);
        printf("Sum of odd numbers = %d\n", oddSum);

    } while (1);
    puts("Thanks!");
    return 0;
}
