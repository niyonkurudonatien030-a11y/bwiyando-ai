#include <stdio.h>
#define N 6

int main(void)
{
    int a[N] = {8, 3, 6, 1, 9, 2};
    int i, j, key;

    for (i = 1; i < N; i++)
    {
        key = a[i];
        j = i - 1;

        while (j >= 0 && a[j] > key)
        {
            a[j + 1] = a[j];
            j--;
        }
        a[j + 1] = key;
    }

    for (i = 0; i < N; i++)
        printf("%d ", a[i]);
    printf("\n");
    return 0;
}
