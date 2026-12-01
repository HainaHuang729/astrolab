# AstroLab reference for `backend/cli.py`

[Function index](../../README.md) · [Source file](../../../../backend/cli.py)

## `_expand_inputs`

```python
def _expand_inputs(items: list[str]) -> list[Path]
```

> Expand files, directories, and glob patterns into sorted unique image paths.

[Source](../../../../backend/cli.py#L51-L71)

## `_load_file`

```python
def _load_file(path: Path) -> tuple[Any, dict[str, Any]]
```

[Source](../../../../backend/cli.py#L74-L75)

## `_write_new_file`

```python
def _write_new_file(path: Path, raw: bytes) -> None
```

[Source](../../../../backend/cli.py#L78-L85)

## `_check_output_paths`

```python
def _check_output_paths(outputs: list[tuple[Path, Path]]) -> bool
```

> Reject conflicts for the entire batch before creating any outputs.

[Source](../../../../backend/cli.py#L88-L110)

## `_check_output_paths.comparison_key`

```python
def comparison_key(path: Path) -> str
```

[Source](../../../../backend/cli.py#L90-L94)

## `_save_file`

```python
def _save_file( data: Any, header: dict[str, Any], out_path: Path, fmt: str | None = None, apply_stf: bool = False, linked_stf: bool = True, icc_profile: str = "srgb", *, overwrite: bool = True, ) -> Path
```

[Source](../../../../backend/cli.py#L113-L143)

## `cmd_info`

```python
def cmd_info(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L146-L161)

## `cmd_inspect`

```python
def cmd_inspect(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L164-L198)

## `cmd_stack`

```python
def cmd_stack(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L201-L252)

## `_batch_run_steps`

```python
def _batch_run_steps( inputs: list[str], output: str, steps: list[dict[str, Any]], fmt: str | None, ) -> int
```

[Source](../../../../backend/cli.py#L255-L287)

## `cmd_auto`

```python
def cmd_auto(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L290-L295)

## `cmd_process`

```python
def cmd_process(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L298-L304)

## `cmd_convert`

```python
def cmd_convert(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L307-L339)

## `cmd_serve`

```python
def cmd_serve(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L342-L349)

## `cmd_list_ops`

```python
def cmd_list_ops(_: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L352-L358)

## `cmd_run_op`

```python
def cmd_run_op(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L361-L376)

## `cmd_benchmark`

```python
def cmd_benchmark(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L379-L393)

## `cmd_solve`

```python
def cmd_solve(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L396-L420)

## `cmd_mosaic`

```python
def cmd_mosaic(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L423-L442)

## `_parse_xy`

```python
def _parse_xy(raw: str | None) -> tuple[float, float] | None
```

[Source](../../../../backend/cli.py#L445-L451)

## `cmd_hdr`

```python
def cmd_hdr(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L454-L467)

## `cmd_comet`

```python
def cmd_comet(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L470-L489)

## `cmd_deband`

```python
def cmd_deband(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L492-L505)

## `cmd_diagnose`

```python
def cmd_diagnose(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L508-L524)

## `cmd_ai_run`

```python
def cmd_ai_run(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L527-L542)

## `cmd_catalog`

```python
def cmd_catalog(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L545-L567)

## `cmd_accel`

```python
def cmd_accel(_args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L570-L573)

## `cmd_build_app`

```python
def cmd_build_app(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L576-L579)

## `cmd_spfc`

```python
def cmd_spfc(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L582-L598)

## `cmd_mgc`

```python
def cmd_mgc(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L601-L625)

## `cmd_bxt_lite`

```python
def cmd_bxt_lite(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L628-L645)

## `cmd_continuum`

```python
def cmd_continuum(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L648-L660)

## `cmd_blend`

```python
def cmd_blend(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L663-L669)

## `cmd_align`

```python
def cmd_align(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L672-L681)

## `cmd_nsg`

```python
def cmd_nsg(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L684-L690)

## `cmd_drizzle`

```python
def cmd_drizzle(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L693-L705)

## `build_parser`

```python
def build_parser() -> argparse.ArgumentParser
```

[Source](../../../../backend/cli.py#L708-L985)

## `_cmd_photometry`

```python
def _cmd_photometry(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L988-L1012)

## `main`

```python
def main(argv: list[str] | None = None) -> int
```

[Source](../../../../backend/cli.py#L1015-L1022) · [Call site in process_registry_demo.py](../../../../examples/process_registry_demo.py#L69)
