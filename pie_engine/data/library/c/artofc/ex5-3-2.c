#include <stdio.h>

int main(void)
{
    int n;
    int i;

    printf("Enter an integer number: ");
    scanf("%d", &n);

    for (i = 1; i <= 20; i++)
        printf("%d x %d = %d\n", i, n, i * n);

    return 0;
}
