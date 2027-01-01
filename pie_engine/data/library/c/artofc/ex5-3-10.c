#include <stdio.h>

int main(void)
{
    int n;
    int i;
    unsigned long long result = 1;

    printf("Enter n (0 to 20): ");
    if (scanf("%d", &n) != 1 || n < 0 || n > 20)
    {
        printf("Enter an integer from 0 to 20.\n");
        return 1;
    }

    for (i = 2; i <= n; i++)
    {
        result *= (unsigned long long)i;
    }

    printf("%d! = %llu\n", n, result);
    return 0;
}
