"""
A position in px as a file holds it (P1357): `round_px`, shared by the routing and by both renderers, so the router
imports no renderer.
"""


def round_px(value):
    """A position as the file holds it, rounded once, here: an int when the value is whole, else a float rounded to 3
    places."""
    value = round(value, 3)
    return int(value) if value == int(value) else value
