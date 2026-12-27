"""What the downloaded app runs when it's opened."""
import os
import sys

# There's no console window, so there's nowhere to print to.
sys.stdout = sys.stdout or open(os.devnull, "w", encoding="utf-8")
sys.stderr = sys.stderr or open(os.devnull, "w", encoding="utf-8")

from jobhunter.installed import main  # noqa: E402

sys.exit(main())
