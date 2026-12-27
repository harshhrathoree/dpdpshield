# DPDP Shield: how we work

A proxy that masks Indian PII before it reaches an LLM. Its owner is new to AI engineering and is building it to learn.
Read `docs/ROADMAP.md` for the next subtask and `docs/ARCHITECTURE.md` for the design.

## Routine for every subtask
1. **Before:** explain in simple English what will change, in which file, and why.
2. **Change:** small, plain code. Comments say why. No clever tricks.
3. **Test:** run it, show the real output, and give the command to repeat it.
4. **After:** walk through the code and define each new term.
5. **Document:** update `docs/TESTING.md`, `docs/phases/phase-N.md`, `docs/ROADMAP.md`, and `DECISIONS.md` if a choice was made.
6. **Commit, then stop** and wait for the go-ahead.

At the end of a phase, turn `docs/phases/phase-N.md` into a full guide, like `phase-0.md`:
- what we achieved, and what is still not built
- how the files work together
- every file's code, explained piece by piece: what it does and why we used it
- a few questions to check understanding, and the new terms

Then run all tests, update `docs/ARCHITECTURE.md` and `README.md`, push the phase branch and open a pull request. The owner merges it.

## Rules
- Never use real personal data. All names and values are made up.
- Never write message text or PII to logs, errors or the database.
- If a safety step fails, don't call the LLM.
- Never tune detectors on `eval/messages_test.jsonl`. Use `eval/messages_dev.jsonl`.
- Only report numbers we measured. Say "DPDP-aligned", never "compliant".
- Docs must separate what works from what is planned.
- Check current library docs before adding or upgrading a library.
- Don't add features that aren't in the roadmap without asking.

## Commands
- Install: `uv sync`
- Test: `uv run pytest`
- Run: `uv run uvicorn shield.main:app --reload`
