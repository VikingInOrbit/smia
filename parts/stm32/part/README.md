# @TITLE@

`app` is your own code. STM32CubeMX makes everything else in this folder.

## Set it up once

1. In STM32CubeMX, choose your chip or board, and set up the pins and the clock.
2. Under Project Manager, set:
   - Project Name: `@name@`
   - Project Location: the `stm32` folder in this repository
   - Toolchain / IDE: `CMake`
3. Under Code Generator, keep "Keep User Code when re-generating" on.
4. Choose Generate Code. You should now see `@name@.ioc`, `CMakeLists.txt`, `Core`
   and `Drivers` beside `app`. If they ended up in another folder, move them here.
5. Add this at the end of the new `CMakeLists.txt`. CubeMX makes that file only
   once, so your lines stay:

   ```cmake
   add_subdirectory(app)
   target_link_libraries(${CMAKE_PROJECT_NAME} app)
   ```

6. Use your code in `Core/Src/main.c`, only between the `USER CODE` comments. The
   pin names here are from a board with a light called LD2:

   ```c
   /* USER CODE BEGIN Includes */
   #include "@name@.h"
   /* USER CODE END Includes */

   /* USER CODE BEGIN 3 */
   HAL_GPIO_WritePin(LD2_GPIO_Port, LD2_Pin,
                     @name@_led_is_on(HAL_GetTick()) ? GPIO_PIN_SET : GPIO_PIN_RESET);
   ```

## Build and test

The firmware needs the Arm compiler, which comes with ST's VS Code extension or
STM32CubeCLT:

```
cmake --preset Debug
cmake --build --preset Debug
```

The tests of `app` run on the computer, with an ordinary C compiler:

```
cmake -S app -B build/app
cmake --build build/app
ctest --test-dir build/app -C Debug --output-on-failure
```

## What belongs to whom

| Files | Who changes them |
| --- | --- |
| `app` | You |
| `CMakeLists.txt` | You, after CubeMX has made it |
| `Core` | CubeMX. Your lines stay only between `USER CODE BEGIN` and `USER CODE END` |
| `Drivers`, `cmake`, the startup and linker files | CubeMX |
| `@name@.ioc` | CubeMX. This is your pin and clock setup, so commit it |
