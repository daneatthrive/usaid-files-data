# USAID Files: structured data

The 459 files that usaid.gov posted as the "USAID Files", in two releases: batch 1 (248 files; first captured by the Internet
Archive on 2026-11-25) and batch 2 (211 files; first captured on 2026-12-03). This repository holds the files as posted,
proof that each copy is what usaid.gov served, the text of every page, and one row for each thing a document shows USAID (or a party
it funds) doing, paying for, asking for or proposing, with the exact words and the page. It holds no judgment of the activities.

Version v1.0. Compiled by Kevin Bass (@kevinnbass). Corrections are welcome as issues: name the row (`uid`) and the page.
One analysis built on these rows; not needed to use them: https://github.com/kevinnbass/usaid-files-analysis

## What is here
| path | what | size |
|---|---|---|
| `documents.tsv` | one line per file: title and type as usaid.gov lists it, address on usaid.gov, SHA-256, how the copy was proven, pages, what the document is, rows | 459 files |
| `originals/` | the files as posted | 456 files, 251 MB |
| `text/<id>.txt` | the text of every page, with a marker line before each page saying where the words came from | 3831 pages: 2780 text layer, 1021 OCR of page image, 17 machine transcript of video segment, 13 spreadsheet sheet |
| `rows.jsonl`, `rows.tsv` | one row per thing a document shows: exact quotation, page, who, with whom, where, kind of activity, evidence grade, how the row was settled | 4491 rows |
| `rows_excluded.jsonl` | rows kept off the table, with how they were settled | 53 rows |
| `awards/` | award numbers the documents print, with the award's record at USAspending.gov (whole-award totals) | |
| `proof/` | how each copy was shown to be what usaid.gov served | |
| `method/` | the written contracts the readers worked under, which model did each stage, and the scripts and check tables about copies, text and rows | |
| `FIELDS.md` | every column explained | |

## How each copy was proven
usaid.gov refuses scripted downloads, so the bytes came from public mirrors and were accepted only on proof: 456 files are identical to the
copy the Internet Archive captured from usaid.gov (or to the member of USAID's own ZIP it captured), and 3 carry in their file name the
first digits of their own SHA-256, which match. `proof/verification.tsv` has every check.

## What a row is
One thing a document shows USAID, or a party it says USAID funds, doing, paying for, asking for or proposing, with words copied exactly
from one page. Each row has an evidence grade: **paid for** (the document shows USAID funding: an award, an amount, a purchase, a named
grantee, or it presents the work as USAID's own program), **done** (staff shown doing it, or reported as done or under way, no funding
shown), **proposed** (a plan, draft, recommendation or funding request), **discussed** (raised or briefed, no USAID action shown).

## How the rows were made and checked
1. Text layers were extracted; scanned and image pages were read by OCR and the videos machine-transcribed (model: `gemini-3.8-flash`).
2. A reader (model: `claude-opus-5-5`, as were all later readers; `method/models.tsv`) read every document under a written contract and wrote the rows (3990 rows). A script re-found every quotation, word for word, on its page.
3. A second, independent reader checked every row against its page and read every page again for what was missed (468 rows added), working on files into which faults had been planted without its knowledge: it caught 270 of 273.
4. Disputed rows went to a referee, a third reader, which caught 98 of 100 planted items.
5. A later third reading of every page added 33 rows, each accepted by its two auditors or, where they differed, by the supervisor after reading the page.
6. Every quotation of a row that carries a test mark (see Limits, 2) and stands only in OCR text was compared with the page image (104 quotations: 104 exact).

## Limits
1. The administration chose which files to post. Nothing here is a share of USAID's work or budget, and nothing here shows what was not posted.
2. The rows were written by AI readers (models in `method/models.tsv`) under a contract that also asked them to mark six tests, defined in the contracts (`method/contracts/`). Those marks are not in this repository.
3. The rows are not a complete list of everything the documents show. The only measured miss rate concerns passages that meet a test: to measure what it still misses, 139 known passages were hidden from the third readers; they found 110 again by the same passage. How many other passages were missed was never measured.
4. The 3 videos are left out by size; they are listed in `documents.tsv` with address and SHA-256: `information-disorder-and-its-threat-to-democracy-2022-01-05-at-10-00-gmt-8-87b4a4fb90f9.mp4` (87b4a4fb90f9deb3...); `usaid-only-the-other-epidemic-disinformation-webinar-session-1-79a6af8d07be.mp4` (79a6af8d07be7ac8...); `the-other-epidemic-disinformation-webinar-session-2-sanitized-8a13349effc2.mp4` (8a13349effc2c85f...).
5. Grades say what one document shows, not whether something happened: a draft or proposal is graded *proposed* even where another document shows it was done.
6. Struck-through text. A document can show words struck through (a deletion in a tracked-changes draft, or a marking struck at release). On the 1021 pages read by OCR such words are marked `~~...~~` in `text/`. On the 2780 pages with a text layer, every row was checked for quoting them by the lines drawn on the page: a near-horizontal thin line across the middle of a word counts as a strike. It cannot see a deletion shown only by colour or a strike drawn as a character, and it takes a line that meets table rules at both ends for a rule; struck text on a page image that the OCR did not mark would not be seen either. 3100 struck words were found in 87 documents; 23 quotations of 22 rows contain one (17 of them a struck "SBU" marking). 246 quotations could not be placed as a word sequence on their page; the 40 of them on pages with struck words were looked at by their words only. Rows resting on struck words were corrected (1 kept off the table, 1 changed); the others stand, each with its decision in `method/checks/struck_text_hits.tsv`; `method/checks/struck_text_docs.tsv` gives the check of every document.

## Licence
Original documents: U.S. government documents as posted on usaid.gov. Works of the U.S. government are not subject to copyright in the United States; material from other parties inside them remains theirs.
Tables and text made here: CC BY 4.0. Scripts: MIT. Full terms: `LICENSE.md`.

