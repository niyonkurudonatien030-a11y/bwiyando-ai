#include <stdio.h>

void printFile(const char *name)
{
    FILE *fp = fopen(name, "r");
    char line[256];

    if (fp == NULL)
    {
        perror(name);
        return;
    }
    while (fgets(line, sizeof line, fp) != NULL)
        fputs(line, stdout);
    fclose(fp);
}

int main(void)
{
    printFile("first.txt");
    printFile("second.txt");
    return 0;
}
