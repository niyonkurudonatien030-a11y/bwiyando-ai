#include <stdio.h>
#include <string.h>

int main(void)
{
    char filename[256], pattern[128], line[1024];
    FILE *fp;
    int lineNumber = 0;

    printf("File name: ");
    if (scanf("%255s", filename) != 1)
        return 1;
    printf("Pattern (no spaces): ");
    if (scanf("%127s", pattern) != 1)
        return 1;
    fp = fopen(filename, "r");
    if (fp == NULL)
    {
        perror(filename);
        return 1;
    }

    while (fgets(line, sizeof line, fp) != NULL)
    {
        lineNumber++;
        if (strstr(line, pattern) != NULL)
            printf("%d: %s", lineNumber, line);
    }
    fclose(fp);
    return 0;
}
