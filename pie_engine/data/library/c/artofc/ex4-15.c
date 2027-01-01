#include <stdio.h>

int main(void)
{
    int a[6], r, c;

    printf("Enter six integers: ");
    for (r = 0; r < 6; ++r)
        scanf("%d", &a[r]);

    for (r = 0; r < 3; ++r)
    {
        for (c = 0; c < 2; ++c)
            printf("| %3d ", a[r * 2 + c]);
        printf("|\n");
    }
    return 0;
}
