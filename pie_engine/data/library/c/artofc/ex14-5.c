#include <stdio.h>

int main(void)
{
    FILE *fp = fopen("input.txt", "r");
    char line[256];
    int lineNumber = 1;

    if (fp == NULL)
    {
        perror("input.txt");
        return 1;
    }

    while (fgets(line, sizeof line, fp) != NULL)
        printf("%3d: %s", lineNumber++, line);

    fclose(fp);
    return 0;
}
