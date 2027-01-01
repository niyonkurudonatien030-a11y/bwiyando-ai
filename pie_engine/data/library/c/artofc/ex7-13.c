#include <stdio.h>
#define MAX 100

int main(void)
{
    int a[MAX], n = 0, value, i, minI = 0, maxI = 0, temp;

    printf("Enter integers (999 ends): ");
    while (n < MAX && scanf("%d", &value) == 1 && value != 999)
        a[n++] = value;
    if (n == 0)
    {
        puts("No values.");
        return 0;
    }

    for (i = 1; i < n; ++i)
    {
        if (a[i] < a[minI])
            minI = i;
        if (a[i] > a[maxI])
            maxI = i;
    }
    temp = a[minI];
    a[minI] = a[maxI];
    a[maxI] = temp;
    for (i = 0; i < n; ++i)

        printf("%d ", a[i]);
    putchar('\n');
    return 0;
}
