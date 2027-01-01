#include <stdio.h>
#include <string.h>

typedef struct
{
    char name[40];
    char town[40];
} Person;

void readPerson(Person *p)
{
    printf("Enter name: ");
    scanf("%39s", p->name);
    printf("Enter town or city: ");
    scanf("%39s", p->town);
}

int searchTown(const Person people[], int n, Person *wanted)
{
    int i;
    for (i = 0; i < n; ++i)
        if (strcmp(people[i].name, wanted->name) == 0)
        {
            strcpy(wanted->town, people[i].town);
            return 1;
        }
    return 0;
}

int main(void)
{
    Person people[3], wanted = {"", ""};
    int i;
    for (i = 0; i < 3; ++i)
        readPerson(&people[i]);

    printf("Enter the name of the person to search for: ");
    scanf("%39s", wanted.name);
    if (searchTown(people, 3, &wanted))
        printf("This person lives in %s\n", wanted.town);
    else
        puts("This person is not in the list.");
    return 0;
}
