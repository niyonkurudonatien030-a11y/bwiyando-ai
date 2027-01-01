#include <stdio.h>

int main(void)
{
    char filename[256];
    FILE *fp;
    int ch;

    printf("File name: ");
    if (scanf("%255s", filename) != 1)
        return 1;
    fp = fopen(filename, "r");
    if (fp == NULL)
    {
        perror(filename);
        return 1;
    }

    while ((ch = fgetc(fp)) != EOF)
        putchar(ch);
    fclose(fp);
    return 0;
}
