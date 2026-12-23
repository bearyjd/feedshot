"""One thread for each numeric library, as in CI: parallel test workers would otherwise each
start a thread per CPU. A value already in the environment wins.

This package is imported before any test module or ``conftest.py`` in it. The libraries read
these variables when they load, so nothing here may import numpy or cv2 first.
"""

import os

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OPENCV_FOR_THREADS_NUM"):
    os.environ.setdefault(_name, "1")
