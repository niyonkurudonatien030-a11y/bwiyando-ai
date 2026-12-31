#include <stdio.h>

struct student {
    char name[32];
    int mark;
};

union number {
    int i;
    float f;
};

int main(void) {
    struct student s = {"Aline", 80};
    union number n;
    n.i = 7;
    printf("%s %d %d\n", s.name, s.mark, n.i);
    return 0;
}
