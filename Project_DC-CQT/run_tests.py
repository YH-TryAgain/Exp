import importlib.util
import tempfile
from pathlib import Path


def main() -> None:
    for path in sorted(Path("tests").glob("test_*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        for name in sorted(dir(module)):
            if not name.startswith("test_"):
                continue
            func = getattr(module, name)
            print(f"RUN {path.name}::{name}")
            if func.__code__.co_argcount == 1:
                with tempfile.TemporaryDirectory() as tmp:
                    func(Path(tmp))
            else:
                func()
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
