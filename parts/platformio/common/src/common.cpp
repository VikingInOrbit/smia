#include "common.h"

int common_limit(int value, int lowest, int highest)
{
    if (value < lowest) {
        return lowest;
    }
    return value > highest ? highest : value;
}
