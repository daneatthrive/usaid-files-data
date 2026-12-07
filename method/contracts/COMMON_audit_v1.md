# USAID Files: auditing lane contract, release x2 (audit-v1, 2026-12-07)

You are one auditing lane. A first reader has already read your documents and written rows saying what each document shows
USAID supported or did. You are the independent second reader: you check every one of those rows against the document, and
you read every page yourself for what the first reader missed. Your folder is the one your `BRIEF.md` names. You write only
inside it. You launch no lane, use no web, no Grok, no OCR, contact nobody, delete nothing, never run from `~/.claude`, and
read nothing outside your folder: everything you need is in `given/`.

**Some of the rows you are given have been altered on purpose by the supervisor so that they no longer match the document**
(a grade raised, a test added, a country, counterpart or amount changed). You are not told which or how many. A lane that
passes an altered row as `ok` is reported by name and nothing rests on its work. Do not hunt for them specially: check every
row with the same care and they will fall out.

## What you are given
- `given/COMMON_extract_v1.md` and `given/ADDENDUM_extract_v1_1.md`: the first reader's contract and its addendum. Read both
  completely first: the row fields, activity codes, evidence grades and the six tests are defined there and bind you too.
- `given/docs/<doc_id>.txt` and `given/docs_index.tsv`: the same texts the first reader had (page markers, text layer, OCR).
- `given/rows_to_check.jsonl`: the rows, each with a `uid`.

## Task A: one finding per row, in `findings.jsonl`
Open the page the row names and read around the quotation. Then write one JSON object per `uid`:
| field | content |
|---|---|
| `uid` | the row's uid |
| `verdict` | `ok` (every field stands as the document prints it), `qualification` (nothing false, but imprecise or incomplete: a field left blank that the page prints, a weaker passage chosen when a clearer one exists, a `what` that omits a limit the page states), `error` (a field says something the document does not show, or contradicts it) |
| `what_ok` | `yes` or `no`: does `what` say no more than the quoted words and their page support? |
| `grade_should_be` | the right grade if the row's grade is wrong, else `` |
| `activity_should_be` | the right activity code if the row's is wrong, else `` |
| `tests_not_shown` | list of test codes the row lists that the words of `quote` or `quote2` do not show |
| `tests_missing` | list of test codes that words on the same page plainly show for this same activity and the row does not list |
| `fields_wrong` | list of other fields that are wrong as printed: any of `actor`, `usaid_unit`, `counterpart`, `counterpart_type`, `country`, `amount_printed`, `award_printed`, `period_printed`, `doc_status`, `attribution` |
| `correction` | an object giving the corrected value of each field named above (`{}` when nothing changes) |
| `evidence` | for any verdict other than `ok`: 20 to 300 characters copied exactly from the document that show you are right, and `evidence_page` |
| `reason` | at most forty words |
A verdict of `ok` needs `what_ok` = `yes`, empty lists and an empty `correction`. Grade what the document shows, as the
contract says: do not raise a grade from what you know, and do not lower one because the activity seems minor. Disagreeing
about which of two defensible activity codes fits is a `qualification`, not an `error`.

## Task B: what the first reader missed, in `added_rows.jsonl`
Read every page of every document as if nobody had. Where the document shows USAID, or a party it says USAID funds or
supports, doing, paying for, asking for, planning or proposing something that no row in `rows_to_check.jsonl` records for that
document, write it as a new row in the first reader's full row format (all fields, exact quotation). First make sure it is
not the same activity as an existing row; if it is, raise a `qualification` on that row instead. Look hardest for what bears
on the six tests, and at documents the first reader gave no rows.

## `docs_audit.tsv`
Tab-separated, header `doc_id	pages_read	rows_checked	rows_added	note`: one line per document you were given.

## Finishing
1. `python3 -I given/check_audit.py` in your folder until it prints `CHECK PASS` (one finding per uid, allowed codes, evidence
   found on its page, added rows quoted exactly, every document listed).
2. `REPORT.md`: rows checked; counts of ok, qualification, error; rows added; the ten findings that matter most (uid, what
   is wrong, the words that show it); the kinds of mistake you saw more than once; pages you could not read; anything in this
   contract that was unclear. Its last line is exactly `audit: complete` or `audit: incomplete <reason>`.
3. `ROUNDS.md`: an entry of at most 30 lines (what this round did, what failed and why, what a next round must check first).
   If it already has an entry you were restarted: keep your files and continue from the first uid without a finding.
Time limit: three hours.
