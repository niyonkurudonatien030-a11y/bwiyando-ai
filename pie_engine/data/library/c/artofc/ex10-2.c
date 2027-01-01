#include <stdio.h>
#define N 6

int main(void)
{
    int a[N] = {7, 2, 9, 1, 5, 3};
    int i, j, temp, swapped;

    for (i = 0; i < N - 1; i++)
    {
        swapped = 0;
        for (j = 0; j < N - 1 - i; j++)
        {
            if (a[j] > a[j + 1])
            {
                temp = a[j];
                a[j] = a[j + 1];
                a[j + 1] = temp;
                swapped = 1;
            }
        }
        if (!swapped)
            break;
    }

    for (i = 0; i < N; i++)

        printf("%d ", a[i]);
    printf("\n");
    return 0;
}
