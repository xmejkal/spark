"""
The words of the published flow page's script (the --web page's NOW sentences are in page_words.py) and of what it says of a request (P829, P1067): the Send, Cancel, Copy and Withdraw
words, the waiting and last-request lines, the picks' lines and the answers to a request that ran or was refused. They
are read where flow_page.py builds the script's inert words block. It imports only flow_codes, the offer keys and
BUTTON_WORD.
"""

from spark.flow.flow_codes import BUILD_BOARD, BUTTON_WORD, PICK, WRITE_REQUIREMENTS

#: The page's script (P829 PR 3): every word the script shows, for the kinds of offer the page sends (`SENDABLE`), written
#: into the page's inert words block; the script fills in a time, an offer's label or spark's own line. No word says "done" alone.
CONFIRM_STALE = "These steps may be marked out of date: %s."
SEND, CANCEL, COPY, WITHDRAW = "Send", "Cancel", "Copy", "Withdraw"
#: What Copy puts on the clipboard: the command that carries the request to spark.
PAGE_COMMAND = "/spark:page"
WAITING_SAYS = "Sent at %s. Nothing has run yet. To run it, type /spark:page in Claude Code."
#: Said once the delete is done: Claude may have started the request before it, so its answer still shows.
WITHDRAWN_SAYS = "Withdrawn. If Claude had already started it, its answer shows here."
#: A write the database refused: the page puts its state back.
NOT_SENT_SAYS = "Could not send. Nothing ran."
NOT_WITHDRAWN_SAYS = "Could not withdraw. The request still waits."
#: The intro of the published page, for its owner, is put in place of PAGE_INTRO by the script.
PUBLISHED_INTRO = "Where this project stands. Use a %s to ask spark for a step; Claude runs it at your next /spark:page." % BUTTON_WORD
WAITING_FOR = "Waiting for Claude: %s."
#: The last request under the NOW box (P1062): its time in the browser's zone and its label, then what the page says of it.
LAST_REQUEST_SAYS = "Your last request, %s: %s."
#: The last request's words when its offer is no longer on the page (the review of #1619): by its kind, else one sentence.
LAST_REQUEST_KINDS = {PICK: "a pick", WRITE_REQUIREMENTS: "the parts list", BUILD_BOARD: "the build"}
LAST_REQUEST_OTHER = "a step this page no longer shows"
#: Several picks in one Send (P1067, the P1038 design of 2026-11-23): each need's radios, "not now" first; the Send of the
#: picks named by the count and their needs (PICKS_SAID: one, many), with CHOOSE_FIRST under it while none is chosen; the
#: Send box's last line; the wait; an ok answer; and the last request's words when its picks left the page.
NOT_NOW = "not now"
PICKS_SAID = ("%d pick (%s)", "%d picks (%s)")
SEND_PICKS = "Send %s"
CHOOSE_FIRST = "Choose a part first."
PICKS_TOGETHER_MESSAGE = "Spark checks the picks together. If one fails, spark saves none."
WAITING_PICKS_SAYS = "Sent at %s: %s. Nothing has run yet. To run it, type /spark:page in Claude Code."
LAST_REQUEST_PICKS = "your picks"
#: The script's two joins (P1067): between the needs PICKS_SAID names, and between a pick's label and its words in the Send box.
NEEDS_JOIN, LABEL_JOIN = ", ", ": "
NEW_STATE = "Reload to see the new state."
#: What the page says when a step ran ok, by its kind: what it did and what is not done yet.
RAN_OK_SAYS = {PICK: "Saved as the pick. Nothing is built yet. " + NEW_STATE,
               WRITE_REQUIREMENTS: "The parts list is written. Nothing is built yet. " + NEW_STATE,
               BUILD_BOARD: "The board builds. It is not wired, not flashed and not simulated yet. " + NEW_STATE}
#: Several picks that ran ok (P1067): not a kind, so it stays out of RAN_OK_SAYS.
RAN_OK_PICKS_SAYS = "Saved as the picks. Nothing is built yet. " + NEW_STATE
#: A step of another kind that ran ok, with spark's own line (`ran <label>: ok`); the page sends no other kind today.
RAN_OTHER_SAYS = "Spark says: %s. " + NEW_STATE
#: The note after an ok answer that has one: a build that built while its simulation could not run (P1008), or the
#: notes of a parts-list write, such as the entries it kept that no pick explains (P1139).
RAN_NOTE_SAYS = "Note: %s."
RAN_PROBLEMS_SAYS = "Ran, with problems: %s. " + NEW_STATE
#: Said first of several picks that ran with problems (P1067): PickParts saves all of them or none.
NO_PICK_SAVED_SAYS = "No pick was saved."
COULD_NOT_RUN_SAYS = "Could not run: %s. " + NEW_STATE
#: What the page says of each refusal of `flow.py run-request`, by the code's name: nothing ran, in grey, never red.
REFUSED_SAYS = {"request_stale": "Nothing ran. The project changed after you clicked. Reload this page and click again.",
                "request_not_offered": "Nothing ran. Spark cannot run this step now. Reload this page to see the steps you can ask for.",
                "request_in_chat": "Nothing ran. This step is asked in the chat: tell Claude.",
                "request_malformed": "Nothing ran. The request could not be read. Reload the page and click again."}
#: The refusals of a request of several picks (P1067): as REFUSED_SAYS, but one that spark cannot save now.
REFUSED_PICKS_SAYS = "Nothing ran. Spark cannot save one of these picks now. Reload this page and choose again."
REFUSED_PICKS = dict(REFUSED_SAYS, request_not_offered=REFUSED_PICKS_SAYS)
#: The mark of a request that ran nothing: a dash, grey.
NOT_RUN_MARK = "–"
