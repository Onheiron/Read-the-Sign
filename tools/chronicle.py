"""Tell a playtest transcript as a tale (the game's own chronicle.py does the telling).

python tools/chronicle.py TRANSCRIPT [OUT]
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from read_the_sign.chronicle import tell  # noqa: E402

tale = tell(pathlib.Path(sys.argv[1]).read_text())
if len(sys.argv) > 2:
    pathlib.Path(sys.argv[2]).write_text(tale + "\n")
else:
    print(tale)
