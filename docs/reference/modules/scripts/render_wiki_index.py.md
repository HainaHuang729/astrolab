# AstroLab reference for `scripts/render_wiki_index.py`

[Function index](../../README.md) · [Source file](../../../../scripts/render_wiki_index.py)

## `render`

```python
def render(index: str, repository: str) -> str
```

Implementation excerpt

~~~python
base = f"https://github.com/{repository}/blob/main/docs/reference/"
return re.sub(r"(\]\()((?:modules/|\.\./)[^)\n]+)(\))",
              lambda m: m[1] + urljoin(base, m[2]) + m[3], index)
~~~

[Source](../../../../scripts/render_wiki_index.py#L9-L12)
