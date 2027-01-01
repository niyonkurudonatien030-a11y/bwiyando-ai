#include <stdio.h>

int main(void)
{
    int width, side, row, col;
    char again = 'y';

    printf("This program builds an upside-down tower!\n");

    while (again == 'y' || again == 'Y')
    {
        printf("How wide should the tower be?\n");
        printf("Enter an odd number between 3 and 15: ");
        if (scanf("%d", &width) != 1)
            return 1;
        if (width < 3 || width > 15 || width % 2 == 0)
        {
            printf("Invalid width.\n");
            continue;
        }

        /* squares of side width, width-2, ..., 1, each centred on the tower */
        for (side = width; side >= 1; side -= 2)
        {
            for (row = 0; row < side; row++)
            {
                for (col = 0; col < (width - side) / 2; col++)
                    putchar(' ');
                for (col = 0; col < side; col++)
                    putchar('*');
                putchar('\n');
            }
        }

        printf("Do you want to build another tower? (y/n) ");
        if (scanf(" %c", &again) != 1)
            return 1;
        printf("\n");
    }
    return 0;
}
