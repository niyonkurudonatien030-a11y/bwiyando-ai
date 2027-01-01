#include <stdio.h>
#define MAX2(a, b) (((a) > (b)) ? (a) : (b))
#define MAX3(a, b, c) (MAX2(MAX2((a), (b)), (c)))

int main(void)
{
    printf("Maximum = %d\n", MAX3(20, 10, -5));
    return 0;
}
