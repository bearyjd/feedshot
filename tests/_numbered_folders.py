"""Fresh private folders without ``tmp_path_factory.mktemp``, which lists every folder made so far
on each call and so costs more with every test of a run."""

import itertools
from collections.abc import Iterator
from pathlib import Path


def numbered_folders(parent: Path) -> Iterator[Path]:
    """Empty folders ``0``, ``1``, ... in ``parent`` that only you can open, made one at a time."""
    for number in itertools.count():
        folder = parent / str(number)
        folder.mkdir(mode=0o700)
        yield folder
