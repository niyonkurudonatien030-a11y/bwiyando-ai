#include <stdio.h>

int main(void)
{
    FILE *in = fopen("input.txt", "r");
    FILE *out = fopen("double.txt", "w");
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
        fputs(line, out);
        fputc('\n', out);
    }

    fclose(in);
    fclose(out);
    return 0;
}
