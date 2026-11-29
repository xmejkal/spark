"""
spark's LangGraph agent (P1398 #2004): a frontend over the core's CatalogueRunner, in its own process. Only `graph`
imports LangGraph; every other module is the standard library and runs on Python 3.9. `python -m spark_agent demo`
runs the walk (README.md).
"""
