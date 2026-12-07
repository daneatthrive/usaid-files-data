# USAID Files: adjudicating lane contract, release x3 (adjudicate-v1, 2026-12-07)

You are one adjudicating lane: the third reader. A first reader wrote rows saying what each document shows USAID supported or
did. An auditor then checked every row and added rows the first reader missed. You settle what is still open: the rows on
which the auditor disagreed with the first reader, and the rows nobody has checked (chiefly the auditor's added rows). Your folder is the
one your `BRIEF.md` names. You write only inside it. You launch no lane, use no web, no Grok, no OCR, contact nobody, delete
nothing, never run from `~/.claude`, and read nothing outside your folder: everything you need is in `given/`.

**Some items have been altered on purpose by the supervisor**: a finding that proposes a change the document does not
support, or an added row with a field changed. You are not told which or how many. A lane that waves one through is
reported by name. Do not hunt for them: decide every item from the page and they will fall out.

## What you are given
- `given/COMMON_extract_v1.md`, `given/ADDENDUM_extract_v1_1.md`: the reading contract (row fields, activity codes, evidence
  grades, the six tests). `given/COMMON_audit_v1.md`, `given/ADDENDUM_audit_v1_1.md`: the auditing contract (what a finding
  is). Read all four completely first; their definitions bind you.
- `given/docs/<doc_id>.txt`, `given/docs_index.tsv`: the document texts (page markers, text layer, OCR).
- `given/items.jsonl`: your items. Each has an `item_id` and a `kind`:
  - `finding`: `row` is the first reader's row; `finding` is the auditor's finding on it (verdict, proposed changes,
    evidence, reason).
  - `added_row`: `row` is a row nobody has checked yet (most were added by the auditor; a few are first-reader rows whose
    audit did not count).

## One decision per item, in `decisions.jsonl`
Open the page, read around the quotation, and decide from the document alone. Neither reader is presumed right.
| field | content |
|---|---|
| `item_id` | the item's id |
| `decision` | for a `finding`: `uphold_finding` (the auditor is right; the row changes as the finding says), `uphold_row` (the row stands as written; the finding is wrong or not shown), `amend` (the row must change, but not exactly as the finding says). For an `added_row`: `accept` (it stands as written), `amend` (it stands with your corrections), `reject` (it is not a USAID activity under the reading contract, or its quotation does not show it, or it repeats an activity a row of the same document already records: then name that row's uid in `reason`) |
| `final` | an object giving the final value of every field that must differ from `row` as given: any of `grade`, `activity`, `tests` (the complete final list), `tests_why`, `attribution`, `what`, `actor`, `usaid_unit`, `counterpart`, `counterpart_type`, `country`, `amount_printed`, `award_printed`, `period_printed`, `doc_status`. `{}` for `uphold_row`, `accept` and `reject` |
| `evidence`, `evidence_page` | 20 to 300 characters copied exactly from the document that show your decision is right, and the page they stand on. Always required |
| `reason` | at most forty words |
Rules of judgment, as in the two contracts: grade what the document shows (a purchase by USAID itself is `A_funded`; a
meeting, a training given by staff, an offer or a request shows no money and is `B_done`; a plan or draft is `C_proposed`).
A test stands only if words in the row's `quote` or `quote2` show it; if the showing words are elsewhere on the page, say so
in `reason` and do not list the test. A disagreement between two defensible activity codes is settled for the row as
written. When `final` changes `tests`, give `tests_why` for the final list, and `attribution` if `T3` is in it.

## Finishing
1. `python3 -I given/check_adjudicate.py` in your folder until it prints `CHECK PASS` (one decision per item, allowed codes,
   evidence found on its page, `final` consistent with the decision).
2. `REPORT.md`: items decided; counts per decision; the ten decisions that matter most (item, what was at stake, the words
   that settle it); kinds of mistake by the first reader or the auditor seen more than once; anything in this contract that
   was unclear. Its last line is exactly `adjudication: complete` or `adjudication: incomplete <reason>`.
3. `ROUNDS.md`: an entry of at most 30 lines. If it already has an entry you were restarted: keep your files and continue
   from the first item without a decision.
Time limit: three hours.
