# @TITLE@

In this folder, with your own board in place of `uno`:

```
uvx platformio project init --board uno
uvx platformio run --environment uno --target upload
uvx platformio test --environment native
```

The first adds the board and is needed once. The last tests the code in `lib` on
the computer, and needs GCC. The PlatformIO extension in VS Code works too: open
this folder in it.

| Folder | Holds |
| --- | --- |
| `src` | The program |
| `lib` | Your own libraries, one folder each |
| `include` | Header files that only `src` uses |
| `test` | Tests, one folder each, with names that start with `test_` |
