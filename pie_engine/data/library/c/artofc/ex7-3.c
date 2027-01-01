#include <stdio.h>

int main(void)
{
    int a[5] = {1, 4, 7, 9, 12};
    int b[4] = {2, 3, 8, 10};
    int merged[9];
    int i = 0, j = 0, k = 0;

    while (i < 5 && j < 4)
    {
        if (a[i] < b[j])
            merged[k++] = a[i++];
        else
            merged[k++] = b[j++];
    }
    while (i < 5)
        merged[k++] = a[i++];
    while (j < 4)
        merged[k++] = b[j++];

    for (i = 0; i < 9; i++)
        printf("%d ", merged[i]);
    printf("\n");
    return 0;
}
