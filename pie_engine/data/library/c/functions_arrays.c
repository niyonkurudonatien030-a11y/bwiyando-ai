#include <stdio.h>

int largest(const int values[], int n) {
    int best = values[0];
    for (int i = 1; i < n; i++)
        if (values[i] > best)
            best = values[i];
    return best;
}

int main(void) {
    int v[] = {4, 19, 7};
    printf("%d\n", largest(v, (int)(sizeof v / sizeof v[0])));
    return 0;
}
