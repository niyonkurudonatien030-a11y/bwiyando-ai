#include <stdio.h>
#include <string.h>

static void remove_newline(char text[])
{
    text[strcspn(text, "\n")] = '\0';
}

int main(void)
{
    char name[100], firstName[100];

    printf("Enter name: ");
    if (fgets(name, sizeof name, stdin) == NULL)
        return 1;
    remove_newline(name);

    printf("Enter first name: ");
    if (fgets(firstName, sizeof firstName, stdin) == NULL)
        return 1;
    remove_newline(firstName);

    printf("%s %s\n", name, firstName);
    return 0;
}
