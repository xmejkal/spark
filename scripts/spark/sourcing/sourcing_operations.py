"""
The sourcing Operations on the core by the `op` each prints, for the frontends (P726 PR 2 and PR 3): the twenty-seven
sourcing operations of this table on `part_operation.PartOperation`, and `show-run-cost` (`cost.py`, P2064), on the core's `Operation`. The table is a module, not the area's `__init__`, because that imports
nothing (the wave 5 cycles, P676), as design's `design_operations` is.
"""

from spark.sourcing.fetch_documents import FetchDocuments
from spark.sourcing.find_documents import FindDocuments
from spark.sourcing.import_drawer import ImportDrawer
from spark.sourcing.index_passages import IndexPassages
from spark.sourcing.find_kept import FindKept
from spark.sourcing.find_passages import FindPassages
from spark.sourcing.keep_file import KeepFile
from spark.sourcing.keep_picture import KeepPicture
from spark.sourcing.list_catalog import ListCatalog
from spark.sourcing.list_drawer import ListDrawer
from spark.sourcing.list_parts import ListParts
from spark.sourcing.list_signals import ListSignals
from spark.sourcing.list_unverified import ListUnverified
from spark.sourcing.make_picture import MakePicture
from spark.sourcing.mark_step import MarkStep
from spark.sourcing.picture_frame import DrawPictureFrame
from spark.sourcing.promote_record import PromoteRecord
from spark.sourcing.read_datasheet import ReadDatasheet
from spark.sourcing.resolve_sources import ResolveSources
from spark.sourcing.set_drawer import SetDrawer
from spark.sourcing.set_facts import SetFacts
from spark.sourcing.set_features import SetFeatures
from spark.sourcing.set_function import SetFunction
from spark.sourcing.show_model import ShowModel
from spark.sourcing.show_part import ShowPart
from spark.sourcing.show_run_cost import ShowRunCost
from spark.sourcing.validate_parts import ValidateParts
from spark.sourcing.write_skeleton import WriteSkeleton

# --- MVP ---
OPERATIONS = {operation.name: operation for operation in (
    ListParts, ShowPart, ValidateParts, ListSignals, ListUnverified, WriteSkeleton, ResolveSources, FetchDocuments, FindDocuments, KeepFile,
    KeepPicture, DrawPictureFrame, MakePicture, ShowModel,
    ReadDatasheet, FindKept, IndexPassages, FindPassages, PromoteRecord, ListCatalog, ListDrawer, MarkStep, SetDrawer, ImportDrawer, SetFunction, SetFacts, SetFeatures, ShowRunCost)}
# --- end MVP ---
