#include <stdio.h>

int main(void)
{
    int limit;
    int value;
    int sum = 0;

    printf("Enter the limit: ");
    scanf("%d", &limit);

    while (sum < limit)
    {
        printf("Enter an integer number: ");
        scanf("%d", &value);
        sum += value;
    }

    printf("The limit of %d is reached or exceeded!\n", limit);
    return 0;
}
