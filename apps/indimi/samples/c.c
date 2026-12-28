#include <stdio.h>

int main(void) {
    int total = 0;
    printf("Muraho!\n");
    for (int n = 1; n <= 5; n++) {
        int square = n * n;
        printf("%d\n", square);
        total += square;
    }
    printf("Sum: %d\n", total);
    return 0;
}
