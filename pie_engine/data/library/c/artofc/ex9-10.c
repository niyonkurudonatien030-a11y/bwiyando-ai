#include <stdio.h>
#define MAX_PARTS 20
#define MAX_TESTS 10

int read_number(const char *prompt, int low, int high)
{
    int n;
    do
    {
        printf("%s", prompt);
        if (scanf("%d", &n) != 1)
            return low;
    } while (n < low || n > high);
    return n;
}

int main(void)
{
    int result[MAX_PARTS][MAX_TESTS] = {{0}};
    int N, M, p, t, value, i, j, small, fatal, rejected;

    N = read_number("How many parts (1-20)? ", 1, MAX_PARTS);
    M = read_number("How many tests (1-10)? ", 1, MAX_TESTS);
    puts("Enter part test result triples (0 0 0 ends):");
    while (scanf("%d%d%d", &p, &t, &value) == 3 && !(p == 0 && t == 0 && value == 0))
    {
        if (p < 1 || p > N || t < 1 || t > M || (value != 1 && value != 3))
        {
            puts("Invalid test record; ignored.");
            continue;
        }
        result[p - 1][t - 1] = value;
    }

    puts("Results per part:");
    for (i = 0; i < N; ++i)
    {
        small = fatal = 0;
        for (j = 0; j < M; ++j)
        {
            if (result[i][j] == 1)
                small++;
            if (result[i][j] == 3)
                fatal++;
        }
        rejected = fatal > 0 || small >= 3;
        printf("Part %d:", i + 1);
        for (j = 0; j < M; ++j)
            printf(" %d", result[i][j]);
        printf(" %s\n", rejected ? "rejected" : "accepted");
    }

    puts("Results per test (none, small, fatal):");
    for (j = 0; j < M; ++j)
    {
        int none = 0, s = 0, f = 0;
        for (i = 0; i < N; ++i)
        {
            if (result[i][j] == 0)
                none++;
            else if (result[i][j] == 1)
                s++;

            else if (result[i][j] == 3)
                f++;
        }
        printf("Test %d: %d %d %d\n", j + 1, none, s, f);
    }
    return 0;
}
