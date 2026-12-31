"""
The breadboard Operations on the core by the `op` each prints, for the frontends (P2064): `write-breadboard-sheet` (`breadboard.py`),
and the four of a part's picture (`parts.py`): `keep-picture`, `picture-frame`, `make-picture` and `features-set`. The
table is a module, because the area's `__init__` imports nothing.
"""

from spark.breadboard.keep_picture import KeepPicture
from spark.breadboard.make_picture import MakePicture
from spark.breadboard.picture_frame import DrawPictureFrame
from spark.breadboard.set_features import SetFeatures
from spark.breadboard.sheet_operation import WriteBreadboardSheet

# --- MVP ---
OPERATIONS = {operation.name: operation for operation in (WriteBreadboardSheet, KeepPicture, DrawPictureFrame, MakePicture, SetFeatures)}
# --- end MVP ---
