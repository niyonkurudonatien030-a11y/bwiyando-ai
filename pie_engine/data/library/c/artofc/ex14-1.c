#include <stdio.h>

int main(void)
{
    FILE *fp;
    char line[256];

    fp = fopen("input.txt", "r");
    if (fp == NULL)
    {
        perror("input.txt");
        return 1;
    }

    while (fgets(line, sizeof line, fp) != NULL)
        fputs(line, stdout);

    fclose(fp);
    return 0;
}
