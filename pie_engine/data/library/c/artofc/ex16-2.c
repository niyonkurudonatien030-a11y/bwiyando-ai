#include <stdio.h>
#include <string.h>

#define MAX_REPORTED 10

int main(int argc, char *argv[])
{
    FILE *a, *b;

    char lineA[512], lineB[512];
    char *ra, *rb;
    int lineNumber = 0;
    int differences = 0;

    if (argc != 3)
    {
        printf("Usage: compare file1 file2\n");
        return 1;
    }
    a = fopen(argv[1], "r");
    b = fopen(argv[2], "r");
    if (a == NULL || b == NULL)
    {
        printf("Could not open both files.\n");
        if (a != NULL)
            fclose(a);
        if (b != NULL)
            fclose(b);
        return 1;
    }

    for (;;)
    {
        ra = fgets(lineA, sizeof lineA, a);
        rb = fgets(lineB, sizeof lineB, b);
        if (ra == NULL && rb == NULL)
            break; /* both files ended together */
        lineNumber++;
        if (ra == NULL)
            lineA[0] = '\0'; /* file 1 is shorter */
        if (rb == NULL)
            lineB[0] = '\0'; /* file 2 is shorter */

        if (strcmp(lineA, lineB) != 0)
        {
            differences++;
            printf("Line %d differs:\n < %s", lineNumber, lineA);
            if (lineA[0] == '\0' || lineA[strlen(lineA) - 1] != '\n')
                printf("\n");
            printf(" > %s", lineB);
            if (lineB[0] == '\0' || lineB[strlen(lineB) - 1] != '\n')
                printf("\n");
            if (differences == MAX_REPORTED)
            {
                printf("(stopped after %d differences)\n", MAX_REPORTED);
                break;
            }
        }
    }

    fclose(a);
    fclose(b);
    if (differences == 0)
        printf("The files are identical.\n");
    return 0;
}
