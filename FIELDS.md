# Fields

## rows.jsonl / rows.tsv / rows_excluded.jsonl
The reading contract (`method/contracts/COMMON_extract_v1.md` and its addendum) defines every field; in short:
| field | content |
|---|---|
| `uid` | the row's id: `x1_..` first reader, `x2_..` added by the audit, `r1_..` third reading |
| `doc_id`, `page` | the document (`documents.tsv`) and the page whose marker precedes the quotation in `text/<doc_id>.txt` |
| `quote` | words copied exactly from that page |
| `quote2_page`, `quote2` | an optional second span on the same or another page |
| `what` | one plain sentence: who did or would do what, with whom, where |
| `actor` | `usaid`, `usaid_funded` (a party the document says USAID funds acts), `usaid_with_usg` |
| `usaid_unit`, `counterpart`, `counterpart_type`, `country` | as the document prints them |
| `activity` | one activity code (list in the contract) |
| `grade` | `A_funded` (paid for), `B_done` (done), `C_proposed` (proposed), `D_discussed` (discussed): what the document shows |
| `amount_printed`, `award_printed`, `period_printed` | exactly as printed |
| `doc_status` | `final`, `draft`, `unknown` |
| `origin` | which reader wrote the row |
| `status`, `settled_by` | how the row was settled (confirmed by the second reader, corrected by the third, corrected at a later check ...) |

## documents.tsv
`proof_of_copy` says how the file was shown to be usaid.gov's; `pages_read_by_ocr` counts pages with no usable text layer; `rows` counts the rows of the document.

## text/<id>.txt
On pages read by OCR, words the page shows struck through are marked `~~...~~` (the OCR's own marks). Pages with a text layer carry no such
mark: a struck word there looks like any other (see the README, Limits).

## method/checks/struck_text_*.tsv
Rows whose quotation includes words the document shows struck through are listed in `method/checks/struck_text_hits.tsv` (row, document,
page, which quotation, how many of its words are struck and which), with the decision on each (`decision`, `reason`; also
`method/checks/struck_text_decisions.tsv`; where a decision also withdrew a test mark, that clause is left out here and stands in the
analysis repository's copy). `struck_text_docs.tsv` says how each document was checked (`scripts/check_struck_text.py`).

## usaid_files.sqlite
The files above in one SQLite file (`schema.sql` gives every CREATE statement with these notes as comments). Built from the files of this repository and nothing else.

### documents
| column | type | content |
|---|---|---|
| `id` | TEXT | the document's id: its text is text/<id>.txt and its card index/doc/<id>.md |
| `batch` | INTEGER | which of the two postings on usaid.gov (1 or 2) |
| `title_on_usaid_gov` | TEXT | the title as usaid.gov lists it |
| `type_on_usaid_gov` | TEXT | the type as usaid.gov lists it (Email, Document, Presentation ...) |
| `filename` | TEXT | the file's name on usaid.gov |
| `address_on_usaid_gov` | TEXT | the file's address on usaid.gov |
| `bytes` | INTEGER | size of the file |
| `sha256` | TEXT | SHA-256 of the file |
| `proof_of_copy` | TEXT | how the file was shown to be usaid.gov's (proof/verification.tsv) |
| `pages` | INTEGER | pages of the document (for a video: ten-minute segments of its transcript) |
| `pages_with_text_layer` | INTEGER | pages with a usable text layer |
| `pages_read_by_ocr` | INTEGER | pages with no usable text layer, read by OCR of the page image |
| `what_the_document_is` | TEXT | a few words on what the document is, written by the first reader |
| `rows` | INTEGER | how many rows of `rows` the document has |
| `file_in_this_repository` | TEXT | path of the file in this repository; empty for the videos (over the size limit) or where originals were not included |
| `text_in_this_repository` | TEXT | path of the text of every page |

### rows
| column | type | content |
|---|---|---|
| `uid` | TEXT | the row's id: `x1_..` first reader, `x2_..` added by the audit, `r1_..` third reading |
| `doc_id` | TEXT | the document (`documents.tsv`) and the page whose marker precedes the quotation in `text/<doc_id>.txt` |
| `page` | INTEGER | the document (`documents.tsv`) and the page whose marker precedes the quotation in `text/<doc_id>.txt` |
| `quote` | TEXT | words copied exactly from that page |
| `quote2_page` | INTEGER | an optional second span on the same or another page |
| `quote2` | TEXT | an optional second span on the same or another page |
| `what` | TEXT | one plain sentence: who did or would do what, with whom, where |
| `actor` | TEXT | `usaid`, `usaid_funded` (a party the document says USAID funds acts), `usaid_with_usg` |
| `usaid_unit` | TEXT | as the document prints them |
| `counterpart` | TEXT | as the document prints them |
| `counterpart_type` | TEXT | as the document prints them |
| `country` | TEXT | as the document prints them |
| `activity` | TEXT | one activity code (list in the contract) |
| `grade` | TEXT | `A_funded` (paid for), `B_done` (done), `C_proposed` (proposed), `D_discussed` (discussed): what the document shows |
| `amount_printed` | TEXT | exactly as printed |
| `award_printed` | TEXT | exactly as printed |
| `period_printed` | TEXT | exactly as printed |
| `doc_status` | TEXT | `final`, `draft`, `unknown` |
| `origin` | TEXT | which reader wrote the row |
| `status` | TEXT | how the row was settled (confirmed by the second reader, corrected by the third, corrected at a later check ...) |
| `settled_by` | TEXT | how the row was settled (confirmed by the second reader, corrected by the third, corrected at a later check ...) |

### row_countries
| column | type | content |
|---|---|---|
| `uid` | TEXT | the row (`rows.uid`) |
| `country` | TEXT | one place of the row's `country`, split on `;` and trimmed, as printed (compared without regard to case); rows with an empty `country` have no line |

### rows_excluded
| column | type | content |
|---|---|---|
| `uid` | TEXT | the row's id: `x1_..` first reader, `x2_..` added by the audit, `r1_..` third reading |
| `doc_id` | TEXT | the document (`documents.tsv`) and the page whose marker precedes the quotation in `text/<doc_id>.txt` |
| `page` | INTEGER | the document (`documents.tsv`) and the page whose marker precedes the quotation in `text/<doc_id>.txt` |
| `quote` | TEXT | words copied exactly from that page |
| `quote2_page` | INTEGER | an optional second span on the same or another page |
| `quote2` | TEXT | an optional second span on the same or another page |
| `what` | TEXT | one plain sentence: who did or would do what, with whom, where |
| `actor` | TEXT | `usaid`, `usaid_funded` (a party the document says USAID funds acts), `usaid_with_usg` |
| `usaid_unit` | TEXT | as the document prints them |
| `counterpart` | TEXT | as the document prints them |
| `counterpart_type` | TEXT | as the document prints them |
| `country` | TEXT | as the document prints them |
| `activity` | TEXT | one activity code (list in the contract) |
| `grade` | TEXT | `A_funded` (paid for), `B_done` (done), `C_proposed` (proposed), `D_discussed` (discussed): what the document shows |
| `amount_printed` | TEXT | exactly as printed |
| `award_printed` | TEXT | exactly as printed |
| `period_printed` | TEXT | exactly as printed |
| `doc_status` | TEXT | `final`, `draft`, `unknown` |
| `origin` | TEXT | which reader wrote the row |
| `status` | TEXT | how the row was settled (confirmed by the second reader, corrected by the third, corrected at a later check ...) |
| `settled_by` | TEXT | how the row was settled (confirmed by the second reader, corrected by the third, corrected at a later check ...) |

### pages
| column | type | content |
|---|---|---|
| `doc_id` | TEXT | the document (`documents.id`) |
| `page` | INTEGER | the page number of the marker line `===== page N [source] =====` in text/<doc_id>.txt |
| `source` | TEXT | where the words came from (the bracket of the marker): text layer, OCR of page image, machine transcript of video segment, spreadsheet sheet; a page can have both a text layer and an OCR line |
| `text` | TEXT | the words of the page exactly as in text/<doc_id>.txt, from after its marker line to the next marker |

### awards
| column | type | content |
|---|---|---|
| `award_id` | TEXT | an award or contract number as the documents print it |
| `rows_citing_it` | INTEGER | how many rows print it |
| `recipient` | TEXT | recipient on USAspending.gov |
| `type` | TEXT | kind of award on USAspending.gov |
| `start` | TEXT | start of the award on USAspending.gov |
| `end` | TEXT | end of the award on USAspending.gov |
| `total_obligation_whole_award` | REAL | total obligated over the whole award on USAspending.gov (US dollars; not the amount of any one activity) |
| `description` | TEXT | the award's description on USAspending.gov |
| `regulator_record_saved` | TEXT | where the project saved the USAspending.gov record (not included in this repository) |

### awards_checked_against_usaspending
| column | type | content |
|---|---|---|
| `award_id` | TEXT | an award or contract number as the documents print it |
| `unique_key` | TEXT | the award's key on USAspending.gov |
| `status` | TEXT | whether the USAspending.gov record was found and saved |
| `recipient` | TEXT | recipient on USAspending.gov |
| `type` | TEXT | kind of award on USAspending.gov |
| `start` | TEXT | start of the award on USAspending.gov |
| `end` | TEXT | end of the award on USAspending.gov |
| `total_obligation` | REAL | total obligated over the whole award on USAspending.gov (US dollars) |
| `total_outlay` | REAL | total paid out over the whole award on USAspending.gov (US dollars) |
| `lake_total_field` | REAL | the same total read from a second copy of USAspending.gov data, for comparison |
| `agrees` | TEXT | whether the two totals agree |
| `description` | TEXT | the award's description on USAspending.gov |
| `saved` | TEXT | where the project saved the USAspending.gov record (not included in this repository) |

### activity_codes
| column | type | content |
|---|---|---|
| `code` | TEXT | an activity code of `rows.activity` |
| `meaning` | TEXT | its meaning in the reading contract (method/contracts/COMMON_extract_v1.md) |

### about
| column | type | content |
|---|---|---|
| `key` | TEXT | what the line gives (version, counts, licence, limits, how_to_answer, tables) |
| `value` | TEXT | the text or number |

### rows_fts, pages_fts
Full-text search (SQLite FTS5, words reduced to their stem, so `platform` also finds `platforms`): `rows_fts` over `what`, `quote`, `quote2`, `counterpart`, `usaid_unit` and `country` of `rows` (joined back by `uid`); `pages_fts` over the `text` of `pages` (joined back by `doc_id` and `page`). Example: `SELECT uid FROM rows_fts WHERE rows_fts MATCH '"information resilience council"'`.

### rows_cited (view)
Each row with its document's `title_on_usaid_gov`, `address_on_usaid_gov` and `type_on_usaid_gov` (the same names as in `documents`) and `grade_in_words` (paid for, done, proposed, discussed), besides the row's own fields. Columns: `uid`, `doc_id`, `title_on_usaid_gov`, `page`, `grade_in_words`, `grade`, `what`, `quote`, `quote2_page`, `quote2`, `actor`, `usaid_unit`, `counterpart`, `counterpart_type`, `country`, `activity`, `amount_printed`, `award_printed`, `period_printed`, `doc_status`, `address_on_usaid_gov`, `type_on_usaid_gov`.

### How to query this database
The block stored after the six rules in `about.how_to_answer` (also in `AGENTS.md` and `schema.sql`):

```text
How to query this database:
- Search the rows: write the search table's own name before MATCH (rows_fts MATCH, not an alias), put every word or phrase in double quotes inside the single quotes, and join them with OR (or AND, NOT):
SELECT c.uid, c.title_on_usaid_gov, c.page, c.grade_in_words, c.quote, c.address_on_usaid_gov FROM rows_fts JOIN rows_cited c ON c.uid = rows_fts.uid WHERE rows_fts MATCH '"facebook" OR "meta"' ORDER BY c.doc_id, c.page, c.uid;
- A figure or a word with a sign in it goes in double quotes the same way:
SELECT c.uid, c.title_on_usaid_gov, c.page, c.grade_in_words, c.amount_printed, c.quote FROM rows_fts JOIN rows_cited c ON c.uid = rows_fts.uid WHERE rows_fts MATCH '"$3 million"' ORDER BY c.doc_id, c.page, c.uid;
- Search the text of every page, with the words around each hit (this also finds words that stand in no row):
SELECT pages_fts.doc_id, pages_fts.page, snippet(pages_fts, 3, '[', ']', ' ... ', 12) AS passage FROM pages_fts WHERE pages_fts MATCH '"media literacy"' ORDER BY rank LIMIT 20;
- Rows for a place (places as the documents print them; COLLATE NOCASE ignores case):
SELECT c.uid, c.title_on_usaid_gov, c.page, c.grade_in_words, c.what, c.quote FROM row_countries rc JOIN rows_cited c ON c.uid = rc.uid WHERE rc.country = 'kenya' COLLATE NOCASE ORDER BY c.doc_id, c.page, c.uid;
- All rows of one document:
SELECT uid, page, grade_in_words, what, quote, quote2_page, quote2 FROM rows_cited WHERE doc_id = 'batch-2-001' ORDER BY page, uid;
- What the activity codes mean:
SELECT code, meaning FROM activity_codes ORDER BY code;
- The view rows_cited has the columns: uid, doc_id, title_on_usaid_gov, page, grade_in_words, grade, what, quote, quote2_page, quote2, actor, usaid_unit, counterpart, counterpart_type, country, activity, amount_printed, award_printed, period_printed, doc_status, address_on_usaid_gov, type_on_usaid_gov. The document's address on usaid.gov is the column address_on_usaid_gov and its title title_on_usaid_gov, the same names as in the table documents.
- The table activity_codes has the columns: code, meaning.
- Inside MATCH, put every word or phrase in double quotes: signs such as $, - or ' break an unquoted search. A ' inside the SQL string is written twice.
- amount_printed is text exactly as the document prints it; it can hold two figures; never sort or sum it.
- A page read both from its text layer and by OCR has two lines in pages (column source).
- There is no table of distinct programs: one program appears in many rows and documents. The analysis repository https://github.com/kevinnbass/usaid-files-analysis groups the rows that meet its six tests into activities.
- With no sqlite3 program, Python's sqlite3 module does the same: import sqlite3; con = sqlite3.connect("usaid_files.sqlite"); print(con.execute("SELECT code, meaning FROM activity_codes ORDER BY code").fetchall())
```
