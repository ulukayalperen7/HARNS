"""Collect Arrow runtime resources without its upstream test data."""

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

hiddenimports = collect_submodules(
    "pyarrow", filter=lambda module: "tests" not in module.split(".")
)
datas = collect_data_files("pyarrow", excludes=["tests/**"])
binaries = collect_dynamic_libs("pyarrow")
