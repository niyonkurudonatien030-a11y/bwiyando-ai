#include <stdio.h>

int main(void)
{
    int row;
    int col;

    for (row = 0; row < 22; row++)
    {
        for (col = 0; col < 40; col++)
            putchar('*');
        putchar('\n');
    }

    return 0;
}
