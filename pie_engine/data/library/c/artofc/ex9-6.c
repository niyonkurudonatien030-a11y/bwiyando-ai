#include <stdio.h>
#include <string.h>
#define N 10
#define LEN 40

void read_names(char names[N][LEN])
{
    int i;
    for (i = 0; i < N; ++i)
    {
        printf("Name %d: ", i + 1);
        if (fgets(names[i], LEN, stdin) == NULL)
            names[i][0] = '\0';
        names[i][strcspn(names[i], "\n")] = '\0';
    }
}

void print_names(const char names[N][LEN])
{
    int i;
    for (i = 0; i < N; ++i)
        puts(names[i]);
}

int main(void)
{
    char names[N][LEN];
    read_names(names);
    print_names(names);
    return 0;
}
