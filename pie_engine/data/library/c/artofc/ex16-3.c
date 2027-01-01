#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct
{
    int day, month, year;
} Date;

typedef struct
{
    char name[80];
    Date birth;

} Person;

/* reads "name day month year" from the file; returns 1 on success */
int read_person(FILE *fp, Person *p)
{
    return fscanf(fp, "%79s%d%d%d", p->name, &p->birth.day, &p->birth.month, &p->birth.year) == 4;
}

/* returns 1 if date a lies before date b */
int before(Date a, Date b)
{
    if (a.year != b.year)
        return a.year < b.year;
    if (a.month != b.month)
        return a.month < b.month;
    return a.day < b.day;
}

/* age in completed years */
int age_years(Date birth, Date today)
{
    int age = today.year - birth.year;
    if (today.month < birth.month || (today.month == birth.month && today.day < birth.day))
        age--;
    return age;
}

int main(int argc, char *argv[])
{
    FILE *fp;
    Date today;
    Person p, oldest;
    int count = 0;
    char longestName[80] = "";

    if (argc != 5)
    {
        printf("Usage: age_calc file DD MM YYYY\n");
        return 1;
    }
    today.day = atoi(argv[2]);
    today.month = atoi(argv[3]);
    today.year = atoi(argv[4]);
    fp = fopen(argv[1], "r");
    if (fp == NULL)
    {
        perror(argv[1]);
        return 1;
    }

    printf("The ages are:\n");
    while (read_person(fp, &p))
    {
        printf("%s is %d years old\n", p.name, age_years(p.birth, today));
        if (count == 0 || before(p.birth, oldest.birth))
            oldest = p; /* the earliest birth date is the oldest */
        if (strlen(p.name) > strlen(longestName))

            strcpy(longestName, p.name);
        count++;
    }
    fclose(fp);

    if (count > 0)
    {
        printf("%s is the oldest of the %d persons in the file.\n", oldest.name, count);
        printf("The person with the longest name is: %s\n", longestName);
    }
    return 0;
}
