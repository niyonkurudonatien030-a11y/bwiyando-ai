#include <stdio.h>
#define N 5

typedef struct
{
    char name[40];
    char firstname[40];
} Person;

void readPerson(Person *p)
{
    printf("Enter surname and firstname: ");
    scanf("%39s%39s", p->name, p->firstname);
}

void printPerson(const Person *p)
{
    printf("%s, %s\n", p->name, p->firstname);
}

int main(void)
{
    Person people[N];
    int i;

    for (i = 0; i < N; i++)
        readPerson(&people[i]);

    printf("People:\n");
    for (i = 0; i < N; i++)
        printPerson(&people[i]);

    return 0;
}
