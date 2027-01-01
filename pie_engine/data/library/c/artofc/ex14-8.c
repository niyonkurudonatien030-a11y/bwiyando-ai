#include <stdio.h>

int main(void)
{
    char filename[256], line[512], pause[8];
    FILE *fp;
    int count = 0;

    printf("File name: ");
    if (scanf("%255s", filename) != 1)
        return 1;
    fp = fopen(filename, "r");
    if (fp == NULL)
    {
        perror(filename);
        return 1;
    }

    while (fgets(line, sizeof line, fp) != NULL)
    {
        fputs(line, stdout);
        count++;
        if (count == 20)
        {
            printf("-- Press Enter for next page --");
            getchar(); /* consume newline left by scanf */
            fgets(pause, sizeof pause, stdin);
            count = 0;
        }
    }
    fclose(fp);
    return 0;
}
