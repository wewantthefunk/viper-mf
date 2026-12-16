# Handoff: viper-mf

Notes for continuing this project in Cursor. Written 2026-12-16 at the end of
the Claude Code sessions (branch `translator-followups`, HEAD `956d087`, clean
working tree; not yet merged to `main`).

## What the project is

viper-mf simulates an IBM mainframe on a PC. It has three parts:

- **Cobra** (`src/`): a COBOL-to-Python *translator*, not a compiler.
- **Boa**: a JCL translator that turns a job into a Python script.
- **Krait**: a CICS emulator.

Generated programs depend on the runtime in `dependencies/cobol_variable.py`.

The generated Python and how it runs matter more than the translator's
internals. Judge every change by the output (the `examples/` folder and
`tests/`). Don't rewrite the translator as a full parser unless that is the
goal.

## Ground rules

1. **Behave like IBM, including the failures.** These must abend, as on a
   mainframe:
   - a missing file;
   - an unset DD;
   - a missing called subprogram.

   Don't make them fail gracefully or default the missing input.
   - If the file has a FILE STATUS, the program gets the status code and
     carries on: 35 (OPEN), 47 (READ not open), 48 (WRITE not open), 42
     (CLOSE not open).
   - Without one, the program abends with U4038 (IGZ0035S / IGZ0020S).
   - A SORT's USING/GIVING open failure abends either way.
2. **Snapshots guard every change.** Keep the golden tests green. Change
   snapshots only on purpose, and review `git diff tests/golden` before
   committing.
3. **Settled design choices; don't "fix" these:**
   - DISPLAY of a COMP-3 field shows its sign and every packed digit
     (S9(2) COMP-3 shows `-001`).
   - Binary COMP fields are not truncated (TRUNC(BIN)).
   - FUNCTION RANDOM(n) returns 1..n.

## Running the tests

```bash
python3 -m unittest discover -s tests -p "test_*.py"   # full suite (46 tests)
python3 -m unittest tests.test_golden                   # snapshots only
VIPER_UPDATE_GOLDEN=1 python3 -m unittest tests.test_golden   # regenerate snapshots
```

### What `tests/test_golden.py` checks

- **`tests/golden/translate/`**: the translation of every example in
  `examples/`.
- **`tests/golden/translate_fixtures/`**: the translation of the fixtures in
  `tests/fixtures/cobol/*.cbl`. New fixtures are found automatically.
- **`tests/golden/translate_jcl/`**: the Boa translation of JCL (examples and
  `tests/fixtures/cobol/*.jcl`).
- **`tests/golden/run/`**: the console output of each program, run on its own.
  - `RUN_EXCLUDED` skips programs that can't be run this way:
    - those whose output changes from day to day (HELLOW52 prints the date);
    - CICS programs, which need Krait.
  - `RUN_EXPECTED_EXIT_CODES` lists each program that should not exit with 0,
    with the reason.
- **`tests/golden/jobs/`**: each job run, with its console output, JES log and
  the files it writes.
  - Random numbers are seeded, so runs repeat.
  - `JOB_EXPECTED_RETURN_CODES` lists the expected highest return codes, such
    as `ABEND=U4038`.
- **Codes are checked in update mode too.** The exit and return-code
  assertions run even with `VIPER_UPDATE_GOLDEN=1`, so regenerating the
  snapshots can't hide a new failure.

`test-records.txt` (repo root) is input data for HELLOW79 and is copied into
the job folder by the tests.

`tests/fixtures/README.md` says what each fixture covers. Some snapshots record
known bugs on purpose.

## Translator layout (src/)

| File | Role |
|---|---|
| `parse_cobol_file.py`, `cobra_main.py` | Entry point: drives a translation |
| `cobol_pre_processor.py` | Source prep (column 72 continuation, paren squeeze) |
| `cobol_source.py` | `SourceLine`, `LineReader`; whole period-ended entries before the PROCEDURE DIVISION |
| `cobol_copy.py` | COPY / REPLACING. `find_copybook` also searches the project's `copybooks/` |
| `cobol_lexer.py` | Word lexer for the PROCEDURE DIVISION and data entries. EXEC blocks still use the old tokens |
| `cobol_data.py` | DATA DIVISION → `DataItem` tree → `Add_Variable` calls |
| `cobol_procedure.py` | PROCEDURE DIVISION → statement tree, then `ProcedureEmitter` (see the next list) |
| `cobol_expressions.py` | Conditions and COMPUTE, emitted natively |
| `cobol_verb_process.py` | `translate_simple_statement`: the **old** string-based emitters for leaf statements |
| `cobra_boilerplate.py` | Generated class skeleton, `main`, error handler |
| `parse_jcl_file.py` | Boa |
| `krait*.py` | CICS emulator |

`ProcedureEmitter` in `cobol_procedure.py` emits these natively:

- paragraphs as methods, with `_run_paragraphs` for fall-through and PERFORM
  THRU;
- GO TO, including DEPENDING ON;
- PERFORM in all its forms;
- IF and EVALUATE;
- NEXT SENTENCE;
- READ and RETURN with AT END;
- SEARCH and SEARCH ALL;
- arithmetic (ADD, SUBTRACT, MULTIPLY, DIVIDE).

### Generated program shape

- **Class and storage:** each program becomes a `<PGM>Class`, with each data
  area held as one memory string.
- **Runtime calls:** the generated code uses runtime helpers such as
  `Get_Variable_Value` and `Set_Variable(...)[1]`.
- **Errors:**
  - The runtime raises `Abend(code, messages)`.
  - The generated `_error_handler` prints `Abend_Report` lines to SYSOUT, then
    raises `RunUnitAbend` (a `BaseException`), which ends the whole run unit.
  - `main` catches it and exits with code 12.
  - A JCL step catches it too. It prints `IEF450I ... ABEND=...` and the
    abend code, then skips the job's later steps (`IEF272I STEP WAS NOT
    EXECUTED`). The job summary shows `Highest Return Code: ABEND=<code>`.
  - Krait catches it as well.
  - viper-mf's own bugs print `VIPR0001S viper-mf internal error: ...`, with
    return code 12 and no abend code.

## Recent history (newest first)

- `956d087`: TODO.md
- `b0d497d`: abends end the job step and skip later steps; WRITE/CLOSE status 48/42
- `a546fba`: mainframe-style abend messages (IEC130I, IGZ0035S, CEE3250C, S0C7, S0C4)
- `a466dd0`: snapshot tests check expected exit and return codes
- `81ca8fb`: INSPECT TALLYING; signed MOVE to text drops the sign; HELLOW79 input; Boa import fix
- `3ea0178` (main): copybook lookup from any directory

Before these, a five-step translator redesign was completed and merged:
snapshots, a statement tree, native control flow, the data-division tree, and
a new lexer and expressions.

## Open work (also in TODO.md)

1. **Move the remaining leaf statements onto the statement tree.**
   - Which statements: MOVE, SET, DISPLAY, CALL, INITIALIZE, STRING/UNSTRING,
     INSPECT, OPEN/CLOSE/WRITE, SORT, EXEC CICS and the like.
   - Where they are today: they still go through `translate_simple_statement`
     in `cobol_verb_process.py`, which works on old string token lists.
   - How to proceed: one verb at a time, with a native emitter in
     `cobol_procedure.py`. Keep the snapshots identical unless a change fixes
     a bug.
   - A related item: the old tokenizer (`string_util.parse_line_tokens`) is
     fragile.
     - It depends on leading spaces.
     - It splits `T(I + 1)` into several operands. SEARCH works around this
       by joining them back together.
     - Moving the verbs off it fixes this.
2. **JCL `COND`** isn't supported. After an abend, every later step is skipped;
   `COND=EVEN` / `COND=ONLY` should be able to override that.
3. **CALL to a missing subprogram** should abend S806. This is untested; add a
   fixture (see `abend_open.cbl` / `abend_job.jcl` for the pattern).

## Conventions

- Work on a branch, not `main`.
- Add a small fixture in `tests/fixtures/cobol/` for any new behaviour.
  - Fixture programs use `LK...` PROGRAM-IDs.
  - Fixtures that test logic DISPLAY numbered check results.
