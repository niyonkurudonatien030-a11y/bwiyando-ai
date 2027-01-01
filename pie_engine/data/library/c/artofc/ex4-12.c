#include <stdio.h>

int main(void)
{
    int amount, d[] = {500, 200, 100, 50, 20, 10, 5, 2, 1};
    int i, count;

    printf("Amount in euro: ");
    if (scanf("%d", &amount) != 1 || amount < 0)
        return 1;

    for (i = 0; i < 9; ++i)
    {
        count = amount / d[i];
        if (count > 0)
            printf("%3d euro: %d\n", d[i], count);
        amount %= d[i];
    }
    return 0;
}
