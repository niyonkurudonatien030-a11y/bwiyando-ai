#include <stdio.h>

int main(void)
{
    int n;

    printf("Enter a digit: ");
    if (scanf("%d", &n) != 1)
        return 1;

    if (n < 0 || n > 9)
    {
        printf("The number you entered is not a digit.\n");
        return 0;
    }

    printf("You have entered the digit ");
    switch (n)
    {
    case 0:
        printf("zero");
        break;
    case 1:
        printf("one");
        break;
    case 2:
        printf("two");
        break;
    case 3:
        printf("three");
        break;
    case 4:
        printf("four");
        break;
    case 5:
        printf("five");
        break;
    case 6:
        printf("six");
        break;

    case 7:
        printf("seven");
        break;
    case 8:
        printf("eight");
        break;
    case 9:
        printf("nine");
        break;
    }
    printf(".\n");
    return 0;
}
