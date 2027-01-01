#include <stdio.h>
#include <string.h>

static void read_line(char *s, size_t n)
{
    if (fgets(s, n, stdin) != NULL)
        s[strcspn(s, "\n")] = '\0';
}

int main(void)
{
    char name[80], first[80], street[100], number[20];
    char zip[20], town[80];

    printf("Surname: ");

    read_line(name, sizeof name);
    printf("First name: ");
    read_line(first, sizeof first);
    printf("Street: ");
    read_line(street, sizeof street);
    printf("Number: ");
    read_line(number, sizeof number);
    printf("Zip code: ");
    read_line(zip, sizeof zip);
    printf("Town: ");
    read_line(town, sizeof town);

    printf("%s %s\n%s %s\n%s\n%s\n", first, name, street, number, zip, town);
    return 0;
}
