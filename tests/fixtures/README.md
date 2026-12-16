# Translator test fixtures

Small COBOL programs and copybooks used only by `tests/test_golden.py`. They exercise
translator paths the examples don't cover: statements and data entries spread over
several lines, COPY ... REPLACING, and INSPECT ... REPLACING and TALLYING, and abends (abend_open.cbl, file_status.cbl, abend_job.jcl). cond_job.jcl checks COND=EVEN and COND=ONLY. s806_call.cbl and s806_job.jcl check a CALL of a program that does not exist. string_verb.cbl checks STRING, and xctl_caller.cbl checks EXEC CICS XCTL.

Their snapshots (`tests/golden/translate_fixtures/`) record what the translator
currently produces, including known bugs. `lookahead_data.cbl` has a one-line
`COPY ... REPLACING` followed by a multi-line one; both copybooks must be inserted
(the one-line form used to swallow the lines after it).
