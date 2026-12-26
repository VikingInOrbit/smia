// Starts @name@. Code that needs the board goes here. Keep everything else in
// lib, where it can be tested without a board.
#include "@name@.h"

#ifdef ARDUINO
#include <Arduino.h>

void setup()
{
    pinMode(LED_BUILTIN, OUTPUT);
}

void loop()
{
    digitalWrite(LED_BUILTIN, @name@_led_is_on(millis()) ? HIGH : LOW);
}

#else

// The native environment has no board, so the program does nothing there.
int main()
{
    return 0;
}

#endif
