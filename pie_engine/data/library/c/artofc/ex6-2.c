#include <math.h>
#include <stdio.h>

int main(void)
{
    int angle;

    printf("Degrees    Sine\n");
    for (angle = 0; angle <= 360; angle += 30)
    {
        double radians = angle * 3.141592653589793 / 180.0;
        printf("%3d       % .4f\n", angle, sin(radians));
    }

    return 0;
}
