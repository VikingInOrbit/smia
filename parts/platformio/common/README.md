# Common

Code that several PlatformIO parts share. To use it in a part, add this to every
environment in its `platformio.ini`, and write `#include <common.h>`:

```ini
lib_deps = symlink://../common
```
