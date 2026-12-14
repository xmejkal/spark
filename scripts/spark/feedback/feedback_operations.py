"""
The feedback Operations on the core by the `op` each prints, for the frontends (P2135): `add-feedback` (`feedback.py add`). The
table is a module, because the area's `__init__` imports nothing.
"""

from spark.feedback.add_feedback import AddFeedback

# --- MVP ---
OPERATIONS = {AddFeedback.name: AddFeedback}
# --- end MVP ---
