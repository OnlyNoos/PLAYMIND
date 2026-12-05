"""Copia al paquete los avisos de licencia incluidos en las dependencias instaladas."""
import importlib.metadata
import shutil
import sys
from pathlib import Path


def main(output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", output / "Python-LICENSE.txt")
    for package in importlib.metadata.distributions():
        name = package.metadata["Name"]
        for file in package.files or ():
            if not file.name.casefold().startswith(("license", "copying", "notice", "third-party")):
                continue
            source = package.locate_file(file)
            if not source.is_file() or file.suffix in {".py", ".pyc"}:
                continue
            target = output / f"{name}-{package.version}" / Path(*file.parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
