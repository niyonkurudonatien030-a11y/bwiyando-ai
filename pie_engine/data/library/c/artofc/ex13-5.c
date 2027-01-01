#include <stdio.h>

#define IS_CAPITAL(c) ((c) >= 'A' && (c) <= 'Z')
#define IS_SMALL(c) ((c) >= 'a' && (c) <= 'z')
#define IS_LETTER(c) (IS_CAPITAL(c) || IS_SMALL(c))

int main(void)
{
    char c;
    printf("Enter a character: ");
    if (scanf(" %c", &c) != 1)
        return 1;
    printf("Is %c a letter? %d\n", c, IS_LETTER(c) ? 1 : 0);
    return 0;
}
