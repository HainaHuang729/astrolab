# AstroLab reference for `backend/cli.py`

[Function index](../../README.md) · [Source file](../../../../backend/cli.py)

## `_expand_inputs`

```python
def _expand_inputs(items: list[str]) -> list[Path]
```

> Expand files, directories, and glob patterns into sorted unique image paths.

[Source](../../../../backend/cli.py#L65-L85)

## `_load_file`

```python
def _load_file(path: Path) -> tuple[Any, dict[str, Any]]
```

[Source](../../../../backend/cli.py#L88-L89)

## `_write_new_file`

```python
def _write_new_file(path: Path, raw: bytes) -> None
```

[Source](../../../../backend/cli.py#L92-L99)

## `_check_output_paths`

```python
def _check_output_paths(outputs: list[tuple[Path, Path]]) -> bool
```

> Reject conflicts for the entire batch before creating any outputs.

[Source](../../../../backend/cli.py#L102-L124)

## `_check_output_paths.comparison_key`

```python
def comparison_key(path: Path) -> str
```

[Source](../../../../backend/cli.py#L104-L108)

## `_save_file`

```python
def _save_file( data: Any, header: dict[str, Any], out_path: Path, fmt: str | None = None, apply_stf: bool = False, linked_stf: bool = True, icc_profile: str = "srgb", *, overwrite: bool = True, ) -> Path
```

[Source](../../../../backend/cli.py#L127-L157)

## `cmd_info`

```python
def cmd_info(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L160-L175)

## `cmd_inspect`

```python
def cmd_inspect(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L178-L212)

## `cmd_stack`

```python
def cmd_stack(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L215-L272)

## `cmd_stack.stage_frames`

```python
def stage_frames(paths: list[Path]) -> list[Path]
```

[Source](../../../../backend/cli.py#L224-L225)

## `_batch_run_steps`

```python
def _batch_run_steps( inputs: list[str], output: str, steps: list[dict[str, Any]], fmt: str | None, ) -> int
```

[Source](../../../../backend/cli.py#L275-L307)

## `cmd_auto`

```python
def cmd_auto(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L310-L315)

## `cmd_process`

```python
def cmd_process(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L318-L324)

## `cmd_convert`

```python
def cmd_convert(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L327-L359)

## `cmd_serve`

```python
def cmd_serve(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L362-L369)

## `cmd_list_ops`

```python
def cmd_list_ops(_: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L372-L378)

## `cmd_run_op`

```python
def cmd_run_op(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L381-L396)

## `cmd_benchmark`

```python
def cmd_benchmark(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L399-L413)

## `cmd_solve`

```python
def cmd_solve(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L416-L440)

## `cmd_mosaic`

```python
def cmd_mosaic(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L443-L462)

## `_parse_xy`

```python
def _parse_xy(raw: str | None) -> tuple[float, float] | None
```

[Source](../../../../backend/cli.py#L465-L471)

## `cmd_hdr`

```python
def cmd_hdr(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L474-L487)

## `cmd_comet`

```python
def cmd_comet(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L490-L509)

## `cmd_deband`

```python
def cmd_deband(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L512-L525)

## `cmd_diagnose`

```python
def cmd_diagnose(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L528-L544)

## `cmd_ai_run`

```python
def cmd_ai_run(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L547-L580)

## `cmd_ai_models`

```python
def cmd_ai_models(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L583-L613)

## `cmd_star_separate`

```python
def cmd_star_separate(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L616-L629)

## `cmd_star_recombine`

```python
def cmd_star_recombine(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L632-L638)

## `cmd_nightscape`

```python
def cmd_nightscape(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L641-L687)

## `cmd_lucky`

```python
def cmd_lucky(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L690-L726)

## `cmd_catalog`

```python
def cmd_catalog(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L729-L751)

## `cmd_accel`

```python
def cmd_accel(_args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L754-L759)

## `cmd_build_app`

```python
def cmd_build_app(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L762-L765)

## `cmd_spfc`

```python
def cmd_spfc(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L768-L784)

## `cmd_mgc`

```python
def cmd_mgc(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L787-L811)

## `cmd_bxt_lite`

```python
def cmd_bxt_lite(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L814-L831)

## `cmd_continuum`

```python
def cmd_continuum(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L834-L846)

## `cmd_blend`

```python
def cmd_blend(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L849-L855)

## `cmd_align`

```python
def cmd_align(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L858-L867)

## `cmd_nsg`

```python
def cmd_nsg(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L870-L876)

## `cmd_drizzle`

```python
def cmd_drizzle(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L879-L891)

## `build_parser`

```python
def build_parser() -> argparse.ArgumentParser
```

[Source](../../../../backend/cli.py#L894-L1235) · [Call site in test_cli_extensions.py](../../../../backend/tests/test_cli_extensions.py#L39)

## `_cmd_photometry`

```python
def _cmd_photometry(args: argparse.Namespace) -> int
```

[Source](../../../../backend/cli.py#L1238-L1274)

## `main`

```python
def main(argv: list[str] | None = None) -> int
```

[Source](../../../../backend/cli.py#L1277-L1284) · [Call site in process_registry_demo.py](../../../../examples/process_registry_demo.py#L69)
