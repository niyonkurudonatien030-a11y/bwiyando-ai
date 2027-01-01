#include <stdio.h>

int main(void)
{
    int i;

    for (i = -3; i <= 25; i += 2)
    {
        printf("%d", i);
        if (i < 25)
            printf(", ");
    }
    printf("\n");

    return 0;
}
