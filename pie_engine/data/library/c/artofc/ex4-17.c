#include <stdio.h>

int main(void)
{
    double a[6];
    int i, r;

    printf("Enter six real numbers: ");

    for (i = 0; i < 6; ++i)
        scanf("%lf", &a[i]);

    printf("-----------------------\n");
    for (r = 0; r < 3; ++r)
    {
        printf("| %8.2f | %8.2f |\n", a[2 * r], a[2 * r + 1]);
        if (r < 2)
            printf("|----------|----------|\n");
    }
    printf("-----------------------\n");
    return 0;
}
