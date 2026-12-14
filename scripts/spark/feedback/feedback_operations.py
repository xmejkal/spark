"""
The feedback Operations on the core by the `op` each prints, for the frontends (P2135): `add-feedback` (`feedback.py add`),
`list-feedback` (`feedback.py list`) and `close-feedback` (`feedback.py close`). The table is a module, because the area's `__init__` imports nothing.
"""

from spark.feedback.add_feedback import AddFeedback
from spark.feedback.close_feedback import CloseFeedback
from spark.feedback.list_feedback import ListFeedback

# --- MVP ---
OPERATIONS = {AddFeedback.name: AddFeedback, ListFeedback.name: ListFeedback, CloseFeedback.name: CloseFeedback}
# --- end MVP ---
