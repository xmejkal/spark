"""Runs of holes (P1529): items on a board of holes cut into straight lines of neighbouring cells. It knows cells and no
words; each board writes its own words. Imports nothing of spark."""

#: Along a column: the same column, the next row down.
DOWN = "down"
#: Along a row: the same row, the next column across.
ACROSS = "across"


# --- MVP ---
def find_runs(items, cell_of, along):
    """The `items` cut into runs, [[item]]: a run is items on neighbouring cells in a line, `along` DOWN (same column, row
    + 1) or ACROSS (same row, column + 1). A single is a run of one, a gap cuts a run, and a run never turns. `cell_of(item)`
    gives (column, row). A run is added to only on the axis it runs along, so a row may be a string when `along` is ACROSS
    (the breadboard's row letter); DOWN needs integer rows. Down the columns the runs go by column, then from the top row; along the rows, by
    row, then from the left (the first item of a run places it)."""
    column_first = along == DOWN
    key = (lambda item: cell_of(item)) if column_first else (lambda item: cell_of(item)[::-1])
    runs = []
    for item in sorted(items, key=key):
        column, row = cell_of(item)
        if runs:
            last_column, last_row = cell_of(runs[-1][-1])
            if (last_column == column and last_row + 1 == row) if column_first else (last_row == row and last_column + 1 == column):
                runs[-1].append(item)
                continue
        runs.append([item])
    return runs


def fewest_runs(items, cell_of, shortest):
    """The runs, down the columns or along the rows, of the direction that gives fewer pieces, where a run shorter than
    `shortest` counts as its items. A tie goes to the direction with fewer runs, then to DOWN. No items give []."""
    down, across = find_runs(items, cell_of, DOWN), find_runs(items, cell_of, ACROSS)

    def weight(runs):
        return (sum(1 if len(run) >= shortest else len(run) for run in runs), len(runs))
    return across if weight(across) < weight(down) else down
# --- end MVP ---
