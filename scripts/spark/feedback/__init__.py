"""
The feedback area (P2135): the person's words to the team about spark, each a feedback note kept private in the store
(`<store>/feedback/<id>/`), with what spark ran and, from a screen, a picture, its marks and what the screen showed. The
Operations are `add-feedback`, `list-feedback` and `close-feedback`; `feedback_operations.OPERATIONS` maps each printed `op`
to its class, for the frontends. This `__init__` imports nothing.
"""
