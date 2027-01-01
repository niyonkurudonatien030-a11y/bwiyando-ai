#include <stdio.h>

int main(void)
{
    int a[6], i, r;

    printf("Enter six integers: ");
    for (i = 0; i < 6; ++i)
        scanf("%d", &a[i]);

    printf("-------------\n");
    for (r = 0; r < 3; ++r)
    {
        printf("| %3d | %3d |\n", a[2 * r], a[2 * r + 1]);
        if (r < 2)
            printf("|-----|-----|\n");
    }
    printf("-------------\n");
    return 0;
}
