# Use it from Python

Install `portable-python` in the environment of your script, with `uv add portable-python` for example.
It needs Python 3.10 or newer.

## Build

```python
from portable_python import BuildSetup, required_python_spec

setup = BuildSetup(required_python_spec("3.15.3"), modules="openssl,sqlite")
setup.compile()
```

This does the same as [`portable-python build`](build.md), in the current folder. `BuildSetup` also
takes a `prefix`. To use a config file, load it first:

```python
from portable_python.versions import PPG

PPG.grab_config("portable-python.yml")
```

## Inspect

```python
from portable_python.inspector import PythonInspector

inspector = PythonInspector("/usr/bin/python3")
print(inspector.represented())

problem = inspector.full_so_report.get_problem(portable=True)
if problem:
    print(f"Not portable: {problem}")
```

This reports [libraries that aren't portable](inspect.md). It leaves out the other check that the
command does, of the python modules that a build by portable-python must have.
