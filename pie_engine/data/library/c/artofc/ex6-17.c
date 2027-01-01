#include <stdio.h>

void empty_square(int size)
{
    int r, c;
    for (r = 0; r < size; ++r)
    {
        for (c = 0; c < size; ++c)
            putchar((r == 0 || r == size - 1 || c == 0 || c == size - 1) ? '*' : ' ');
        putchar('\n');
    }
}

void filled_square(int size)
{
    int r, c;
    for (r = 0; r < size; ++r)
    {
        for (c = 0; c < size; ++c)
            putchar('*');
        putchar('\n');
    }
}

int main(void)
{
    int choice;
    do
    {
        printf("1. Draw empty square\n2. Draw filled square\n3. Stop\nChoice: ");
        if (scanf("%d", &choice) != 1)
            return 1;
        if (choice == 1)
            empty_square(5);
        else if (choice == 2)
            filled_square(5);
        else if (choice != 3)

            puts("Invalid option.");
    } while (choice != 3);
    return 0;
}
