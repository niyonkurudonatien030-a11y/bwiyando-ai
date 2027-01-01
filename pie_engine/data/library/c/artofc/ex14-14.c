#include <stdio.h>
#include <string.h>

int main(void)
{
    FILE *fp;
    char wanted[100], name[100];
    int age;
    int found = 0;

    printf("Enter the name of the person you want to find: ");
    if (scanf("%99s", wanted) != 1)
        return 1;

    fp = fopen("people.txt", "r"); /* the file written by exercise 14.12 */
    if (fp == NULL)
    {
        perror("people.txt");
        return 1;
    }

    /* every record has the form: name: <name> age: <age> */
    while (fscanf(fp, " name: %99s age: %d", name, &age) == 2)
    {
        if (strcmp(name, wanted) == 0)
        {

            printf("name: %s\nage: %d\n", name, age);
            found = 1;
            break;
        }
    }
    fclose(fp);

    if (!found)
        printf("%s is not present in the file.\n", wanted);
    return 0;
}
