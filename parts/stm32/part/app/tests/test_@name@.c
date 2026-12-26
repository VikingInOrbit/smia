/* Tests for @name@. The program returns the number of checks that failed. */
#include <stdio.h>

#include "@name@.h"

static int failures = 0;

static void check(int passed, const char *what)
{
    if (!passed) {
        printf("FAILED: %s\n", what);
        failures++;
    }
}

int main(void)
{
    check(@name@_led_is_on(0), "the light is on first");
    check(!@name@_led_is_on(500), "the light is off after half a second");
    return failures;
}
