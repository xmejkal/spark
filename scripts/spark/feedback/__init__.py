"""
The feedback area (P2135): the person's words to the team about spark, each a feedback note kept private in the store
(`<store>/feedback/<id>/`), with what spark ran and, from a screen, a picture, its marks and what the screen showed. The
Operations `add-feedback`, `list-feedback`, `take-feedback`, `close-feedback` and `answer-feedback` are platform-base's (`platform_base.memory.feedback`, a copy);
`feedback_operations` binds them to spark's store, and its `OPERATIONS` maps each printed `op` to its class, for the
frontends. This `__init__` imports nothing.
"""
