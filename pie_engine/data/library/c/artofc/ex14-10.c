#include <stdio.h>

int main(void)
{
    FILE *a = fopen("numbers1.txt", "r");
    FILE *b = fopen("numbers2.txt", "r");
    FILE *out = fopen("merged.txt", "w");
    int x, y, hasX, hasY;

    if (a == NULL || b == NULL || out == NULL)
    {
        printf("Could not open one or more files.\n");
        if (a)
            fclose(a);
        if (b)
            fclose(b);
        if (out)
            fclose(out);
        return 1;
    }

    hasX = fscanf(a, "%d", &x) == 1;
    hasY = fscanf(b, "%d", &y) == 1;
    while (hasX && hasY)
    {
        if (x <= y)
        {
            fprintf(out, "%d ", x);
            hasX = fscanf(a, "%d", &x) == 1;
        }
        else
        {
            fprintf(out, "%d ", y);
            hasY = fscanf(b, "%d", &y) == 1;
        }
    }
    while (hasX)
    {
        fprintf(out, "%d ", x);
        hasX = fscanf(a, "%d", &x) == 1;
    }
    while (hasY)
    {
        fprintf(out, "%d ", y);
        hasY = fscanf(b, "%d", &y) == 1;
    }

    fclose(a);
    fclose(b);
    fclose(out);
    printf("Merged values written to merged.txt\n");
    return 0;
}
