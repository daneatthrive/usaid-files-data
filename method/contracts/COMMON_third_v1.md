# USAID Files: third-reading lane contract, release r1 (third-v1, 2026-12-07)

You are one third-reading lane among about forty. Two readers have already been through your documents: a first reader wrote
rows saying what each document shows USAID supported or did, and a second reader checked every row and added what was missed.
The rows they settled on are given to you. You are the third reader, and you have one job: **read every page and find the
passages that meet one of the six tests and that no recorded row holds.** Your folder is the one your `BRIEF.md` names. You
write only inside it. You launch no lane, use no web, no Grok, no OCR, contact nobody, delete nothing, never run from
`~/.claude`, and read nothing outside your folder: everything you need is in `given/`.

**The list of recorded rows you are given is not complete: the supervisor has taken some rows out of it on purpose**, to
measure how much a third reader finds. You are not told which or how many. A lane that does not find them again is reported by
name and its documents are read again by another lane. Do not hunt for them specially: read every page with the same care and
they will fall out.

## What you are given
- `given/COMMON_extract_v1.md` and `given/ADDENDUM_extract_v1_1.md`: the earlier readers' contract and its addendum. Read both
  completely first. What a row is, its fields, the activity codes, the evidence grades and the six tests are defined there and
  bind you too.
- `given/docs/<doc_id>.txt` and `given/docs_index.tsv`: the same texts the earlier readers had. Every page starts with a marker
  line `===== page N [...] =====`; a page can be given twice (text layer and OCR of the page image).
- `given/recorded_rows.tsv`: the rows recorded for your documents, sorted by document and page, with columns `rec` (the row's
  id here), `doc_id`, `page`, `grade`, `tests` (codes separated by spaces, often empty), `quote`, `what`. For a long document
  cut into parts you see the rows of all its pages, also pages given to another lane.

## What to write: `rows.jsonl`
One JSON object per line, with **all** the fields of the reading contract, for each passage of which both are true:
1. **Its own words show at least one of the six tests**, as the reading contract defines them and under the rulings below.
   `tests` must not be empty. `tests_why` says, for each code, which quoted words show it. Leave `tests_unclear` as `[]`.
2. **No recorded row already holds it.** That is: no recorded row of this document quotes this passage, and no recorded row of
   this document records this same activity while listing the test your passage shows.
   - A recorded row records the same activity in this document but lists **none** of the tests your passage shows by its own
     words: write your row and begin `note` with `same activity as <rec>:` (the `rec` id), then say what your passage adds.
   - A recorded row already records the activity with that test: write nothing, however much better your passage is.
   - A recorded row quotes this very passage and you think the passage shows a test the row does not list: do not write a row.
     Add a line to `unsure.tsv` with kind `recorded_row_missing_test` (below).
Do not write rows for activities that meet no test: the earlier readers recorded those, and they are not your job.

**When in doubt whether the words show a test, do not write the row.** Add a line to `unsure.tsv` instead: tab-separated,
header `kind	doc_id	page	test	rec	words	why`, where `kind` is `doubt` or `recorded_row_missing_test`, `rec` is the
recorded row concerned (else empty), `words` is at most 200 characters copied from the page, and `why` is at most 30 words.
A third reader who stretches a test does harm; one who lists a doubt does none. The file may have only its header.

## Rulings that bind you (they settled disputes among the earlier readers)
1. Briefing, answering or meeting Congress does not by itself show `T6`. `T6` needs words showing that the activity reaches or
   concerns audiences, speech, persons or public debate in the United States.
2. Monitoring or tracking narratives about USAID (by a security office, a vendor or staff) is `T2`. It is not `T5` unless the
   words show money or staff effort spent on promoting USAID's reputation, visibility or branding.
3. A platform company acting on its own (removing accounts, changing a rule) is not `T1`. `T1` needs the page to show a
   request, report, flag, list or channel from USAID or from a party the document says USAID funds.
4. A draft, proposal, plan, recommendation, funding request or talking point for a future ask is `C_proposed`, whatever you
   believe happened later. A document marked draft, pre-decisional or "for discussion", or carrying tracked edits or comment
   bubbles, has `doc_status` `draft`.
5. "Counter disinformation", "build resilience", "support independent media", media-literacy training, fact-checking as such
   and research about disinformation do not by themselves show a test. The words must show the act the test names.
6. What another party did with no USAID role is not a row. A person is never the subject of a row.
7. A test may rest on `quote` or on `quote2` (reading addendum, ruling 2). Words that stand only elsewhere do not count: extend
   the quotation (up to 600 characters) to include the words that show the test.

## Every document gets a line in `docs.tsv`
Tab-separated, header `doc_id	pages_read	rows	note`. `pages_read` is the number of pages of that document you read; it must
equal the number of pages given to you for it (a page given twice counts once). `rows` is how many rows you wrote for it,
usually 0. `note`: anything a checker must know (a page you could not read), else empty.

## Honesty rules
- A quotation is the document's words or it is nothing: one continuous span copied exactly from the page it names, 40 to 600
  characters. `given/check_third.py` tests every quotation against the page text after collapsing white space.
- Do not fill a field from memory or from general knowledge of USAID. Blank is correct when the document does not say.
- Grade what the document shows. Do not raise a grade from what you know and do not lower one because the activity seems minor.
- Finding nothing new in a document is a normal and honest result. Most pages were read twice before you.

## Finishing
1. Run `python3 -I given/check_third.py` in your folder until it prints `CHECK PASS`. It checks the shape of every row, that
   every row lists a test, every quotation against its page, that no row repeats a recorded row's passage, and that `docs.tsv`
   covers every document with the right page and row counts.
2. Write `REPORT.md`: documents and pages read; rows written, per test and per grade; for each row one line (document, page,
   test, why it is not in a recorded row); how many lines `unsure.tsv` has; pages you could not read; anything in this contract
   that was unclear or forced a bad choice. Its last line is exactly `third: complete` or `third: incomplete <reason>`.
3. Append to `ROUNDS.md` an entry of at most 30 lines: what this round set out to do, what changed, what failed and why, what a
   next round must check first. If `ROUNDS.md` already has entries you were restarted: read it and your own `rows.jsonl` and
   `docs.tsv` first, keep what is there, and continue from the first document without a `docs.tsv` line.
Do not create a file named `DONE`; the supervisor does. A helper script of your own may live in `tools/`; never change anything
in `given/`. Time limit: two hours. If you run short, finish the document you are on, run the checker, and end with
`third: incomplete <which documents remain>`.
