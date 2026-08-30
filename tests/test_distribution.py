from __future__ import annotations

import ast
import pathlib
import tomllib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class DistributionTests(unittest.TestCase):
    def test_all_shipped_python_sources_compile(self):
        failures = []
        for path in (ROOT / "vidchain").rglob("*.py"):
            try:
                compile(path.read_bytes(), str(path), "exec")
            except (SyntaxError, ValueError) as exc:
                failures.append(f"{path.relative_to(ROOT)}: {exc}")
        self.assertEqual([], failures)

    def test_project_uses_one_dynamic_version_source(self):
        config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertNotIn("version", config["project"])
        self.assertIn("version", config["project"]["dynamic"])
        self.assertEqual(
            "vidchain.__version__",
            config["tool"]["setuptools"]["dynamic"]["version"]["attr"],
        )

    def test_console_entry_points_target_real_functions(self):
        config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        for name, target in config["project"]["scripts"].items():
            module_name, function_name = target.split(":", maxsplit=1)
            module_path = ROOT.joinpath(*module_name.split(".")).with_suffix(".py")
            self.assertTrue(module_path.is_file(), f"{name}: missing {module_path}")
            tree = ast.parse(module_path.read_text(encoding="utf-8"))
            functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
            self.assertIn(function_name, functions, f"{name}: missing {function_name}")

    def test_declared_package_data_and_license_exist(self):
        config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertTrue((ROOT / "LICENSE").is_file())
        for pattern in config["tool"]["setuptools"]["package-data"]["vidchain"]:
            matches = list((ROOT / "vidchain").glob(pattern))
            self.assertTrue(matches, f"package-data pattern has no matches: {pattern}")


if __name__ == "__main__":
    unittest.main()
