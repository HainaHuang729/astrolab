# AstroLab reference for `backend/engine/macos_native.py`

[Function index](../../../README.md) · [Source file](../../../../../backend/engine/macos_native.py)

## `pick_local_path_macos`

```python
def pick_local_path_macos( mode: str = "file", prompt: str = "选择天文图像文件", runner: Callable[..., subprocess.CompletedProcess[str]] | None = None, ) -> dict[str, Any]
```

> Open native macOS Finder file or folder selection dialog via osascript.

[Source](../../../../../backend/engine/macos_native.py#L18-L58) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L162)

## `_render_app_icon_png`

```python
def _render_app_icon_png(dest: Path, size: int = 512) -> None
```

> Render an observatory dark-gold aperture vector icon PNG.

[Source](../../../../../backend/engine/macos_native.py#L61-L91)

## `build_macos_app`

```python
def build_macos_app( output_dir: str | Path | None = None, app_name: str = "AstroLab", port: int = 8766, ) -> dict[str, Any]
```

> Generate a double-clickable macOS AstroLab.app desktop bundle supporting FITS/XISF drag-and-drop.

[Source](../../../../../backend/engine/macos_native.py#L94-L218) · [Call site in test_v7.py](../../../../../backend/tests/test_v7.py#L170)
