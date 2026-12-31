#include <stdio.h>

int main(void) {
    int a = 17, b = 5;
    float price = 2.5f;
    char grade = 'A';
    printf("%d %d %d\n", a + b, a / b, a % b);
    printf("%.1f %c\n", price * 2, grade);
    return 0;
}
