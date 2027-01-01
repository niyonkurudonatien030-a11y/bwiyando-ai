#include <stdio.h>
#define N 10

int main(void)
{
    int a[N];
    int i, minIndex = 0, temp;

    printf("Enter 10 integers: ");
    for (i = 0; i < N; i++)
        scanf("%d", &a[i]);

    for (i = 1; i < N; i++)
        if (a[i] < a[minIndex])
            minIndex = i;

    temp = a[0];
    a[0] = a[minIndex];
    a[minIndex] = temp;

    for (i = 0; i < N; i++)
        printf("%d ", a[i]);
    printf("\n");
    return 0;
}
