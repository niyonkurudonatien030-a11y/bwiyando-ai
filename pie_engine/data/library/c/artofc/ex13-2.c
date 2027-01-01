#include <ctype.h>
#include <stdio.h>
#define TOLOWER(c) tolower((unsigned char)(c))

int main(void)
{
    int c;

    printf("Enter characters, end with 0: ");
    while ((c = getchar()) != EOF && c != '0')
    {
        if (c != '\n' && c != ' ')
            putchar(TOLOWER(c));
    }
    putchar('\n');
    return 0;
}
