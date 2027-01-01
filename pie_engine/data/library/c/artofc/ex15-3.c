#include <stdio.h>

typedef struct
{
    int day;
    char month[16];
    int year;
} Date;
typedef struct
{
    char name[40], firstName[40];

    Date dateOfBirth, enrollmentDate;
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
    printf("Date of birth (day month year): ");
    readDate(&p->dateOfBirth);
    printf("Enrollment date (day month year): ");
    readDate(&p->enrollmentDate);
}

void printPerson(Person p)
{
    printf("%s %s\nBorn: ", p.firstName, p.name);
    printDate(p.dateOfBirth);
    printf("\nEnrolled: ");
    printDate(p.enrollmentDate);
    putchar('\n');
}

int main(void)
{
    Person p;
    printf("Surname and first name: ");
    readPerson(&p);
    printPerson(p);
    return 0;
}
