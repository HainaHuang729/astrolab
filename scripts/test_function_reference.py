"""Regression tests for source discovery, import resolution, and the native wiki index."""
import tempfile
import unittest
from pathlib import Path

from generate_function_reference import enumerate_functions, sources, usage_index
from render_wiki_index import render


class FunctionReferenceTests(unittest.TestCase):
    def test_resolves_imports_and_ignores_same_named_local_calls(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = Path("src/pkg/cli.py")
            genuine = Path("examples/run.py")
            unrelated = Path("tests/test_process.py")
            files = {
                source: "def main():\n    return 42\n",
                genuine: "from pkg.cli import main as start\nstart()\n",
                unrelated: "def main():\n    return None\nmain()\n",
            }
            for path, text in files.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text)
            indexed = list(sources(root, list(files)))
            self.assertEqual(usage_index(root, list(files), indexed)[source, "main"], [(genuine, 2)])

    def test_tracks_named_functions_outside_package_roots(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            template = Path("assets/template.html")
            (root / template).parent.mkdir()
            (root / template).write_text("<script>\nfunction drawCanvas() { return 7; }\n</script>\n")
            _, _, functions = next(sources(root, [template]))
            self.assertEqual([(fn.name, fn.start) for fn in functions], [("drawCanvas", 2)])

    def test_excerpt_is_taken_from_the_function_body(self):
        function, = enumerate_functions(b"def twice(x):\n    return 2 * x\n", ".py")
        self.assertEqual(function.excerpt, "return 2 * x")

    def test_objc_method_uses_its_own_source_comment(self):
        source = b"""@implementation Studio
// Queue a Finder request.
- (void)open:(id)sender {}
// Close the backend.
- (void)stop {}
@end
"""
        methods = enumerate_functions(source, ".m")
        self.assertEqual([(method.name, method.doc) for method in methods],
                         [("Studio.open:", "Queue a Finder request."),
                          ("Studio.stop", "Close the backend.")])

    def test_native_index_resolves_relative_links(self):
        index = "[Doc](../Documentation.md)\n[Example](../examples/README.md)\n[A](modules/a.py.md)\n"
        base = "https://github.com/owner/repo/blob/main/docs/"
        self.assertEqual(render(index, "owner/repo"), f"[Doc]({base}Documentation.md)\n"
                         f"[Example]({base}examples/README.md)\n[A]({base}reference/modules/a.py.md)\n")
