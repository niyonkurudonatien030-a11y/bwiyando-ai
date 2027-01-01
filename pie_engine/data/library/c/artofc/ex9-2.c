#include <stdio.h>
#define COLS 10

int main(void)
{
    int table[3][COLS];
    int r, c;

    printf("Enter 20 integers for the first two rows:\n");
    for (r = 0; r < 2; r++)
        for (c = 0; c < COLS; c++)
            scanf("%d", &table[r][c]);

    for (c = 0; c < COLS; c++)
        table[2][c] = table[0][c] + table[1][c];

    for (r = 0; r < 3; r++)
    {
        for (c = 0; c < COLS; c++)
            printf("%4d", table[r][c]);
        printf("\n");
    }
    return 0;
}
