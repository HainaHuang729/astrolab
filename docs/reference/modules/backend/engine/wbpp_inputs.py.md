# AstroLab reference for `backend/engine/wbpp_inputs.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/wbpp_inputs.py)

## `save_wbpp_frame`

```python
def save_wbpp_frame(path: Path, data: np.ndarray) -> Path
```

[Source](../../../../../backend/engine/wbpp_inputs.py#L19-L23)

## `read_wbpp_frame`

```python
def read_wbpp_frame(source: FrameSource) -> np.ndarray
```

[Source](../../../../../backend/engine/wbpp_inputs.py#L26-L27)

## `WBPPStaging.__init__`

```python
def __init__(self) -> None
```

[Source](../../../../../backend/engine/wbpp_inputs.py#L33-L38)

## `WBPPStaging.stage`

```python
def stage(self, paths: Iterable[tuple[str, Path]], *, raw_cfa: bool = False) -> list[StagedEntry]
```

[Source](../../../../../backend/engine/wbpp_inputs.py#L40-L53)

## `WBPPStaging.prepare`

```python
def prepare(self) -> None
```

> Anchor normalized FITS values at zero ADU using a single divisor for the sequence.

[Source](../../../../../backend/engine/wbpp_inputs.py#L55-L64)

## `WBPPStaging.master_header`

```python
def master_header(self) -> dict[str, float]
```

[Source](../../../../../backend/engine/wbpp_inputs.py#L66-L67)
