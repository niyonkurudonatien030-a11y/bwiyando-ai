#include <stdio.h>
#include <string.h>

int main(void) {
    char name[32];
    if (scanf("%31s", name) != 1)
        return 1;
    printf("Hello %s (%zu letters)\n", name, strlen(name));
    return 0;
}
