#include <stdio.h>
#include <string.h>

int main(void)
{
    FILE *fp = fopen("addresses.txt", "r");
    FILE *out = fopen("addresses_copy.txt", "w");
    char line[256];

    if (fp == NULL || out == NULL)
    {
        if (fp)
            fclose(fp);
        if (out)
            fclose(out);
        puts("Could not open address file(s).");
        return 1;
    }

    while (fgets(line, sizeof line, fp) != NULL)
    {
        /* The exercise permits semicolon-delimited or space-delimited input.
            This version preserves each parsed source line as a record. */
        fputs(line, out);
    }
    fclose(fp);
    fclose(out);
    puts("Address records copied to addresses_copy.txt");
    return 0;
}
