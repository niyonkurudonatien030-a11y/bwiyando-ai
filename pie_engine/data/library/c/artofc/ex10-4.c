#include <stdio.h>
#define N 9

int main(void)
{
    int a[N + 1];
    int i, x, pos;

    printf("Enter 9 integers in ascending order: ");
    for (i = 0; i < N; i++)
        scanf("%d", &a[i]);

    for (i = 1; i < N; i++)
    {
        if (a[i] < a[i - 1])
        {
            printf("Input is not sorted.\n");
            return 1;
        }
    }

    printf("Enter the tenth integer: ");
    scanf("%d", &x);

    pos = N;
    while (pos > 0 && a[pos - 1] > x)
    {
        a[pos] = a[pos - 1];
        pos--;
    }
    a[pos] = x;

    for (i = 0; i < N + 1; i++)

        printf("%d ", a[i]);
    printf("\n");
    return 0;
}
