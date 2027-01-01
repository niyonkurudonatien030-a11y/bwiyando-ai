#include <stdio.h>

int main(void)
{
    int i;
    int count = 1;
    int value;
    int maximum;

    printf("Enter 10 integers: ");
    if (scanf("%d", &maximum) != 1)
        return 1;

    for (i = 2; i <= 10; i++)
    {
        if (scanf("%d", &value) != 1)
            return 1;
        if (value > maximum)
        {
            maximum = value;
            count = 1;
        }
        else if (value == maximum)
        {
            count++;
        }
    }

    printf("Maximum = %d\n", maximum);

    printf("It was entered %d time(s).\n", count);
    return 0;
}
