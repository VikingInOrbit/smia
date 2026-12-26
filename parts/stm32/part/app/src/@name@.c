#include "@name@.h"

bool @name@_led_is_on(uint32_t time_ms)
{
    return time_ms % 1000U < 500U;
}
