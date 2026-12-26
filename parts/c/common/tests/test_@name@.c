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
    check(@name@_add(2, 3) == 5, "2 + 3 is 5");
    check(@name@_add(-1, 1) == 0, "-1 + 1 is 0");
    return failures;
}
