#include <stdio.h>

int main(void)
{
    int width, length, i, col, lastCol, direction;
    char again = 'y';

    printf("Welcome to ZIGZAG world!\n");
    while (again == 'y' || again == 'Y')
    {
        printf("How wide do you want your ZIGZAG line?\n");
        printf("Enter a number between 3 and 60: ");
        if (scanf("%d", &width) != 1)
            return 1;
        if (width < 3 || width > 60)
        {
            printf("Invalid width.\n");
            continue;
        }

        col = 0;       /* column of the next block      */
        lastCol = 0;   /* column of the last block drawn */
        direction = 0; /* 0: '\' goes right, 1: '/' goes left */
        for (length = width; length > 0; length /= 2)
        {
            col = lastCol; /* the next portion starts below the turn */
            for (i = 0; i < length; i++)
            {
                printf("%*s%c\n", col, "", direction == 0 ? '\\' : '/');
                lastCol = col;
                col += (direction == 0) ? 1 : -1;
            }
            direction = 1 - direction;
        }

        printf("\nDo you want to draw another ZIGZAG line? (y/n) ");

        if (scanf(" %c", &again) != 1)
            return 1;
        printf("\n");
    }
    return 0;
}
