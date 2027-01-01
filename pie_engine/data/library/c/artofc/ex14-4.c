#include <stdio.h>
#include <string.h>

int main(void)
{
    FILE *in = fopen("double.txt", "r");
    FILE *out = fopen("clean.txt", "w");
    char line[256];

    if (in == NULL || out == NULL)
    {
        printf("Could not open files.\n");
        if (in != NULL)
            fclose(in);
        if (out != NULL)
            fclose(out);
        return 1;
    }

    while (fgets(line, sizeof line, in) != NULL)
    {
        if (strcmp(line, "\n") != 0 && strcmp(line, "\r\n") != 0)
            fputs(line, out);
    }

    fclose(in);
    fclose(out);
    return 0;
}
