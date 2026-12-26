// Tests for @name@. They run on the computer.
#include <unity.h>

#include "@name@.h"

void setUp() {}
void tearDown() {}

void test_light_is_on_first()
{
    TEST_ASSERT_TRUE(@name@_led_is_on(0));
    TEST_ASSERT_TRUE(@name@_led_is_on(499));
}

void test_light_is_off_after_half_a_second()
{
    TEST_ASSERT_FALSE(@name@_led_is_on(500));
}

int main()
{
    UNITY_BEGIN();
    RUN_TEST(test_light_is_on_first);
    RUN_TEST(test_light_is_off_after_half_a_second);
    return UNITY_END();
}
