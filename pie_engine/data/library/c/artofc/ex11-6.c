#include <stdio.h>

void print_string(const char *c)
{
    while (*c != '\0')
    {
        putchar(*c);
        ++c;
    }
}

int main(void)
{

    print_string("Mary, Mary, quite contrary.\n");
    print_string("How does your garden grow?\n");
    return 0;
}
