#include <stdio.h>

typedef struct
{
    int day;
    char month[16];
    int year;
} Date;

typedef struct
{
    char name[40];
    char firstName[40];
    Date dateOfBirth;
} Person;

void readDate(Date *d)
{
    scanf("%d%15s%d", &d->day, d->month, &d->year);
}

void printDate(Date d)
{
    printf("%d %s %d", d.day, d.month, d.year);
}

void readPerson(Person *p)
{
    scanf("%39s%39s", p->name, p->firstName);
    readDate(&p->dateOfBirth);
}

void printPerson(Person p)
{
    printf("%s %s, born ", p.firstName, p.name);
    printDate(p.dateOfBirth);
    putchar('\n');
}

int main(void)
{
    Person p;
    printf("Enter surname firstname day month year: ");
    readPerson(&p);
    printPerson(p);
    return 0;
}
