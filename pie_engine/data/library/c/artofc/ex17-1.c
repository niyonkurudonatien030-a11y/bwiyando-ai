#include <stdio.h>
#include <stdlib.h>

int main(void)
{
    int n, i, j;
    int *a;
    int mainSum = 0, otherSum = 0, maximum;

    printf("Matrix dimension: ");
    scanf("%d", &n);
    if (n <= 0)
        return 1;

    a = malloc((size_t)n * (size_t)n * sizeof *a);
    if (a == NULL)
    {
        printf("Allocation failed.\n");
        return 1;
    }

    printf("Enter the matrix values:\n");
    for (i = 0; i < n; i++)
        for (j = 0; j < n; j++)
            scanf("%d", &a[i * n + j]);

    maximum = a[0];
    for (i = 0; i < n; i++)
    {
        mainSum += a[i * n + i];
        otherSum += a[i * n + (n - 1 - i)];
        for (j = 0; j < n; j++)
            if (a[i * n + j] > maximum)
                maximum = a[i * n + j];
    }

    printf("Main diagonal sum = %d\n", mainSum);
    printf("Other diagonal sum = %d\n", otherSum);

    printf("Maximum = %d\n", maximum);
    free(a);
    return 0;
}
