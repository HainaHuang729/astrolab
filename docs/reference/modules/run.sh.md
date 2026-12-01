# AstroLab reference for `run.sh`

[Function index](../README.md) · [Source file](../../../run.sh)

## `cleanup`

```bash
cleanup()
```

Implementation excerpt

~~~bash
if kill -0 "$SERVER_PID" 2>/dev/null; then
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
fi
~~~

[Source](../../../run.sh#L27-L32)
