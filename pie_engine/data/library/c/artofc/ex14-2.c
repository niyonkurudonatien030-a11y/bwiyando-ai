#include <stdio.h>

int main(void)
{
    FILE *in = fopen("input.txt", "r");
    FILE *out = fopen("copy.txt", "w");
    char line[256];

    if (in == NULL || out == NULL)
    {
        perror("File open");
        if (in != NULL)
            fclose(in);
        if (out != NULL)
            fclose(out);
        return 1;
    }

    while (fgets(line, sizeof line, in) != NULL)
        fputs(line, out);

    fclose(in);
    fclose(out);
    printf("File copied.\n");
    return 0;
}
