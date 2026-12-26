/* The logic of @name@, without anything that needs the chip. */
#ifndef @GUARD@_H
#define @GUARD@_H

#include <stdbool.h>
#include <stdint.h>

/* Tells whether the light is on: half a second on, half a second off.
   Replace this with your own code. */
bool @name@_led_is_on(uint32_t time_ms);

#endif
