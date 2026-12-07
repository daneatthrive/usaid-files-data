# USAID Files: audit of the third reading, contract thirdaudit-v1 (2026-12-07)

You are one auditing lane. Two readers went through released USAID documents and recorded rows saying what each document shows
USAID supported or did. A third reader then read every page again and **proposed more rows**: passages that, it says, meet one
of six tests and stand in no recorded row. You judge each proposed row against its page and against the rows already recorded.
Your folder is the one your `BRIEF.md` names. You write only inside it. You launch no lane, use no web, no Grok, no OCR, contact
nobody, delete nothing, never run from `~/.claude`, and read nothing outside your folder: everything you need is in `given/`.

**Some items have been altered or planted on purpose by the supervisor**: a grade raised, a test added that the page does not
show, a row that is already recorded presented as newly proposed. You are not told which or how many. A lane that passes one is
reported by name and nothing rests on its work. Do not hunt for them specially: judge every item with the same care and they
will fall out.

## What you are given
- `given/COMMON_extract_v1.md` and `given/ADDENDUM_extract_v1_1.md`: the readers' contract and its addendum. Read both completely
  first: what a row is, its fields, the evidence grades and the six tests are defined there and bind you.
- `given/items.jsonl`: the items. Each has `item` and the proposed row's fields (`doc_id`, `page`, `quote`, sometimes `quote2`
  with `quote2_page`, `what`, `actor`, `usaid_unit`, `counterpart`, `country`, `activity`, `grade`, `tests`, `tests_why`,
  `attribution`, `amount_printed`, `award_printed`, `period_printed`, `doc_status`, `note`), plus `text_file` and
  `recorded_file`. `what` and `tests_why` are the third reader's claims, not sources.
- `given/text/<item>.txt`: the page the row cites with the page before and after it, as the readers had them (markers
  `===== page N [...] =====`). For a row read from a page image, the item also names `image` (a PNG: open it and look) and the
  text file holds, under its own marker, the words a lane read inside that image.
- `given/recorded/<doc_id>.tsv`: **every** row already recorded for that document (`uid`, `page`, `grade`, `tests`, `quote`,
  `what`).

## What to decide for each item, in `verdicts.jsonl` (one JSON object per item)
| field | content |
|---|---|
| `item` | the item id |
| `new_or_repeat` | `new`: no recorded row of the document quotes this passage or records this same activity. `repeat`: a recorded row already quotes this passage or records this same activity, and it lists the test (or tests) that this row's words show. `adds_test`: a recorded row quotes this passage or records this same activity, but lists none of the tests that this row's words show |
| `of` | for `repeat` and `adds_test`: the `uid` of that recorded row. Otherwise `` |
| `tests` | an object with one entry per code in the item's `tests`: `{"T2": {"verdict": "shown", "fit": "plain"}}`. `verdict` is `shown` only when the words of `quote` or `quote2` themselves show the test as the reading contract defines it and under the rulings below; else `not_shown`. `fit` (for `shown` only, else ``) is `plain`, or `strained` when the words meet the definition only on a stretched reading, or the activity is so routine that a careful lay reader would not expect it under the plain wording of the test given below |
| `actor_ok` | `yes` when the actor is USAID or a party the document shows USAID funds or supports; `no` when it is another agency's or an outside body's own work |
| `grade_right` | `yes` or `no`: is `grade` the grade the document shows for this passage? |
| `right_grade` | for `no`: the right grade. Otherwise `` |
| `reason` | at most 40 words: the words that decide it |

Plain wording of the tests (as a figure for the public words them): `T1` asking platforms to remove, restrict or flag content ·
`T2` monitoring what people, pages and outlets say · `T3` paid or unattributed messaging to shift what audiences believe ·
`T4` support to political actors abroad · `T5` promoting USAID's own image · `T6` reaching or concerning audiences in the
United States.

## Rulings that bind you
1. Briefing, answering or meeting Congress does not by itself show `T6`. `T6` needs words showing that the activity reaches or
   concerns audiences, speech, persons or public debate in the United States.
2. Monitoring or tracking narratives about USAID (by a security office, a vendor or staff) is `T2`. It is not `T5` unless the
   words show money or staff effort spent on promoting USAID's reputation, visibility or branding.
3. A platform company acting on its own (removing accounts, changing a rule) is not `T1`. `T1` needs the page to show a request,
   report, flag, list or channel from USAID or from a party the document says USAID funds.
4. Grades: `A_funded` needs the document to state that USAID pays or paid (an award, an amount, "USAID-funded",
   "USAID-supported", "our program", a named implementing partner under a USAID activity, or a purchase by USAID itself).
   `B_done`: shown as done or under way, no money shown. `C_proposed`: a plan, proposal, draft, recommendation, funding request
   or talking point for a future ask. `D_discussed`: raised or briefed, no USAID action or plan shown. Grade what the document
   shows; never raise a grade from what you know.
5. "Counter disinformation", "build resilience", "support independent media", media-literacy training, fact-checking as such
   and research about disinformation do not by themselves show a test. The words must show the act the test names.
6. Two rows are the same activity only when the document plainly speaks of the same named program, campaign or act (same
   country, same partner, same period). A general programme and one named campaign under it are not the same activity.
Judge each item on its own page. Do not judge whether the activity was good or bad policy.

## Finishing
1. `python3 -I given/check_thirdaudit.py` here until it prints `CHECK PASS`.
2. `REPORT.md`: items judged; counts of `new`, `repeat`, `adds_test`; counts of tests shown and not shown, plain and strained;
   every item you did not pass cleanly (a repeat, a test not shown, a wrong grade, a wrong actor) in one line each; pages that
   were hard to read; anything in this contract that was unclear. Its last line is exactly `thirdaudit: complete` or
   `thirdaudit: incomplete <reason>`.
3. `ROUNDS.md`: an entry of at most 30 lines. If it already has an entry you were restarted: keep your files and continue from
   the first item without a verdict.
Do not create a file named `DONE`. A helper script of your own may live in `tools/`; never change anything in `given/`.
Time limit: two hours.
