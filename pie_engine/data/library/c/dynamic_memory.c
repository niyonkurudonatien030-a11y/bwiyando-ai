#include <stdio.h>
#include <stdlib.h>

int main(void) {
    size_t n = 5;
    int *squares = malloc(n * sizeof *squares);
    if (!squares) return 1;
    for (size_t i = 0; i < n; i++)
        squares[i] = (int)(i * i);
    for (size_t i = 0; i < n; i++)
        printf("%d ", squares[i]);
    printf("\n");
    free(squares);
    return 0;
}
