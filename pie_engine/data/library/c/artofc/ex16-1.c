#include <stdio.h>

int main(int argc, char *argv[])
{
    FILE *in;
    FILE *out;
    int ch;

    if (argc != 3)
    {
        printf("Usage: mycopy source destination\n");
        return 1;
    }

    in = fopen(argv[1], "rb");
    if (in == NULL)
    {
        perror(argv[1]);
        return 1;
    }
    out = fopen(argv[2], "wb");
    if (out == NULL)
    {
        perror(argv[2]);
        fclose(in);
        return 1;
    }

    while ((ch = fgetc(in)) != EOF)
        fputc(ch, out);

    fclose(in);
    fclose(out);
    printf("Copy complete.\n");
    return 0;
}
