# Common

Code that several Python parts share. To use it in a part:

```
uv add --package my-part common
```

Then write `from common.example import double` in that part.
