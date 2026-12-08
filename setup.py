"""Setuptools hooks for shipping styles with a top-level module."""

from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildPyWithStylesheet(build_py):
    """Include Textual CSS in wheels built from a single-module project."""

    def run(self) -> None:
        super().run()
        source = Path(__file__).parent / "limits.tcss"
        target = Path(self.build_lib) / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        self.copy_file(str(source), str(target))


setup(cmdclass={"build_py": BuildPyWithStylesheet})
