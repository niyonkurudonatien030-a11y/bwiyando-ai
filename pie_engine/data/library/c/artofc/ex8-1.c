#include <stdio.h>
#include <string.h>

void readName(char name[], int size)
{
    printf("Enter a name: ");
    if (fgets(name, size, stdin) != NULL)
        name[strcspn(name, "\n")] = '\0';
}

void printName(const char name[])
{
    printf("Name: %s\n", name);
}

int main(void)
{
    char name[80];

    readName(name, sizeof name);
    printName(name);
    return 0;
}
