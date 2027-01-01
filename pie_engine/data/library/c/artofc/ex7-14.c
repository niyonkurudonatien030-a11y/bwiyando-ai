#include <stdio.h>
#define N 20

int main(void)

{
    int a[N], n = N, i, j, k;

    printf("Enter 20 integers: ");
    for (i = 0; i < N; ++i)
        scanf("%d", &a[i]);

    for (i = 0; i < n; ++i)
    {
        j = i + 1;
        while (j < n)
        {
            if (a[j] == a[i])
            {
                for (k = j; k < n - 1; ++k)
                    a[k] = a[k + 1];
                n--;
            }
            else
            {
                j++;
            }
        }
    }

    printf("Cleaned array: ");

    for (i = 0; i < n; ++i)
        printf("%d ", a[i]);
    putchar('\n');
    return 0;
}
