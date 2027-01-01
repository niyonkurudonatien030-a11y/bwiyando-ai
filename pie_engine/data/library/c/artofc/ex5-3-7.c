#include <stdio.h>

int main(void)
{
    int n;
    int i;

    for (;;)
    {
        printf("number: ");
        if (scanf("%d", &n) != 1)
        {
            printf("Invalid input.\n");
            return 1;
        }

        if (n < -30 || n > 30)
        {
            printf("Enter a value from -30 to 30.\n");
            continue;
        }
        if (n == 0)
        {
            break;
        }

        for (i = -30; i <= 30; i++)
        {
            if (i == 0)
            {
                putchar('|');
            }
            else if ((n < 0 && i < 0 && i >= n) || (n > 0 && i > 0 && i <= n))
            {
                putchar('*');
            }
            else
            {
                putchar('.');
            }
        }
        printf(" %d\n", n);
    }
    return 0;
}
