#include <stdio.h>

int readnumber(void);

int main(void)
{
    int number = readnumber();
    printf("The number read is %d\n", number);
    return 0;
}

int readnumber(void)
{
    int n;

    do
    {
        printf("Enter an integer from 0 to 10: ");
        if (scanf("%d", &n) != 1)
            return 0;

    } while (n < 0 || n > 10);

    return n;
}
