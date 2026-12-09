"""LowLight Studio — entry point.

    python main.py                 start the application
    python main.py photo.jpg       start and open an image
    python main.py --self-test     run the automated functional test
"""

import sys

from lowlight_studio.app import run

if __name__ == "__main__":
    sys.exit(run())
