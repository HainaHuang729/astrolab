# AstroLab reference for `examples/process_registry_demo.py`

[Function index](../../README.md) · [Source file](../../../../examples/process_registry_demo.py)

## `make_scene`

```python
def make_scene() -> np.ndarray
```

> Create a linear RGB field with gradients, stars and a periodic stripe.

[Source](../../../../examples/process_registry_demo.py#L24-L35)

## `run_example`

```python
def run_example(operation: str, rgb: np.ndarray) -> np.ndarray
```

> Supply the right input shape and any essential interactive parameters.

[Source](../../../../examples/process_registry_demo.py#L38-L47)

## `main`

```python
def main() -> None
```

Implementation excerpt

~~~python
cli = argparse.ArgumentParser(description=__doc__)
operations = [spec.id for spec in PROCESS_SPECS]
cli.add_argument("operation", choices=["all", *operations])
cli.add_argument("--output-dir", type=Path, help="Optionally save all outputs as new FITS files.")
…
~~~

[Source](../../../../examples/process_registry_demo.py#L50-L65)
