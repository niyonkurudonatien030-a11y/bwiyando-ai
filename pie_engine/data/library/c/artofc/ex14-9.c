#include <stdio.h>

int main(void)
{
    FILE *a = fopen("numbers1.txt", "r");
    FILE *b = fopen("numbers2.txt", "r");
    int x, y, hasX, hasY;

    if (a == NULL || b == NULL)
    {
        printf("Could not open input files.\n");
        if (a != NULL)
            fclose(a);
        if (b != NULL)

            fclose(b);
        return 1;
    }

    hasX = fscanf(a, "%d", &x) == 1;
    hasY = fscanf(b, "%d", &y) == 1;
    while (hasX && hasY)
    {
        if (x <= y)
        {
            printf("%d ", x);
            hasX = fscanf(a, "%d", &x) == 1;
        }

        else
        {
            printf("%d ", y);
            hasY = fscanf(b, "%d", &y) == 1;
        }
    }
    while (hasX)
    {
        printf("%d ", x);
        hasX = fscanf(a, "%d", &x) == 1;
    }
    while (hasY)
    {
        printf("%d ", y);
        hasY = fscanf(b, "%d", &y) == 1;
    }

    putchar('\n');
    fclose(a);
    fclose(b);
    return 0;
}
