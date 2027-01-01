#include <stdio.h>
#include <string.h>

int main(void)
{
    char base[60], extension[20], text[200], filename[90];
    FILE *fp;

    printf("Enter file name: ");
    scanf("%59s", base);
    printf("Enter file extension: ");
    scanf("%19s", extension);
    getchar(); /* consume newline left by scanf */
    printf("Enter your text: ");
    if (fgets(text, sizeof text, stdin) == NULL)
        return 1;

    snprintf(filename, sizeof filename, "%s.%s", base, extension);
    fp = fopen(filename, "w");
    if (fp == NULL)
    {
        perror(filename);
        return 1;
    }
    fputs(text, fp);
    fclose(fp);
    printf("File has been written and closed.\n");
    return 0;
}
