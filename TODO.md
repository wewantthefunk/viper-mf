# Open work

Remaining items from the `translator-followups` branch.

## Statement tree migration (deferred)

Move the remaining statements onto the new statement tree: MOVE, SET,
DISPLAY, CALL and the others that still go through the old line-based
emitters.

## JCL `COND`

`COND` on EXEC statements isn't supported. After an abend every later step
is skipped (IEF272I STEP WAS NOT EXECUTED); `COND=EVEN` and `COND=ONLY`
should be able to make a step run anyway.

## CALL to a missing subprogram

A CALL to a subprogram that doesn't exist should abend with S806, as on
IBM. This hasn't been tested; add a fixture and check the job log.
