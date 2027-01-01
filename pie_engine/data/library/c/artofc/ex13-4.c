#include <stdio.h>

#define IS_CAPITAL(c) ((c) >= 'A' && (c) <= 'Z')
#define IS_SMALL(c) ((c) >= 'a' && (c) <= 'z')

int main(void)
{
    char c;
    printf("Enter a character: ");
    if (scanf(" %c", &c) != 1)
        return 1;
    printf("Capital? %d\n", IS_CAPITAL(c) ? 1 : 0);
    printf("Small? %d\n", IS_SMALL(c) ? 1 : 0);
    return 0;
}
