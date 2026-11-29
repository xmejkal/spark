"""
The agent's tools (P1398): one Tool per Operation of the runner's slice, its name, summary and JSON schema taken from
the core's `CatalogueRunner.describe()`, the one tool list of every frontend. The policy hides what the model must
not set (the project, every Path), so this module filters nothing of its own.
"""

from collections import namedtuple

# --- MVP ---
#: The Python types of a JSON schema's `type`: `bool` is no integer here, though Python calls it one.
JSON_TYPES = {"string": (str,), "boolean": (bool,), "integer": (int,), "number": (int, float), "array": (list,),
              "object": (dict,)}
#: The sentences of a value that does not fit its tool's schema: the key, then what is wrong.
NOT_AN_ARGUMENT, WRONG_TYPE, NOT_A_CHOICE = "%s is no argument of %s", "%s is no %s", "%s is none of %s"


class Tool(namedtuple("Tool", "name summary schema")):
    """Value: one tool a model may call, as the core describes its Operation: `schema` is a JSON object schema."""

    def misfits(self, values):
        """The sentences of each value in `values` that does not fit `schema`, in the order of `values`: [] fits."""
        if not isinstance(values, dict):
            return [WRONG_TYPE % ("the values", "object")]
        properties, sentences = self.schema.get("properties", {}), []
        for key, value in values.items():
            if key not in properties:
                sentences.append(NOT_AN_ARGUMENT % (key, self.name))
            else:
                sentences.extend(misfits_of(key, value, properties[key]))
        return sentences


def misfits_of(key, value, schema):
    """The sentences of `value` of `key` against its property's `schema`: its type, its enum, an array's items."""
    expected = schema.get("type")
    if expected in JSON_TYPES and (not isinstance(value, JSON_TYPES[expected]) or (expected != "boolean" and isinstance(value, bool))):
        return [WRONG_TYPE % (key, expected)]
    if "enum" in schema and value not in schema["enum"]:
        return [NOT_A_CHOICE % (key, ", ".join(map(str, schema["enum"])))]
    if expected == "array" and "items" in schema:
        return [sentence for item in value for sentence in misfits_of(key, item, schema["items"])][:1]
    return []


def tools_of(runner):
    """One Tool per row of `runner.describe()`, in its order: the row's op, summary and arguments as properties."""
    return [Tool(row["op"], row["summary"], {"type": "object", "properties": row["arguments"]})
            for row in runner.describe()["operations"]]
# --- end MVP ---
