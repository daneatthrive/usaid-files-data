# AGENTS.md: answering questions from this repository

This repository holds the 459 files that usaid.gov posted as the "USAID Files", the text of every page, and 4491 rows (one per thing a
document shows USAID, or a party it funds, doing, paying for, asking for or proposing). To answer a question, open
`usaid_files.sqlite` (everything in one SQLite file, built from the other files here) and follow the rules below.

## Open it
With Python (the `sqlite3` module is built in):
```python
import sqlite3
con = sqlite3.connect("usaid_files.sqlite")
print(con.execute("SELECT value FROM about WHERE key = 'version'").fetchone()[0])
for table, n in con.execute("SELECT 'documents', count(*) FROM documents UNION ALL SELECT 'rows', count(*) FROM rows UNION ALL SELECT 'pages', count(*) FROM pages"):
    print(table, n)
```
```text
data-v1.1
documents 459
rows 4491
pages 3831
```
Or with the `sqlite3` program: `sqlite3 usaid_files.sqlite`. Full-text search needs SQLite's FTS5 (built into Python's sqlite3 on
most systems); without it, filter `rows` with `LIKE`.

## The schema in ten lines
```text
documents(id, batch, title_on_usaid_gov, type_on_usaid_gov, address_on_usaid_gov, pages, rows, what_the_document_is, ...): one line per file
rows(uid, doc_id, page, quote, quote2_page, quote2, what, actor, usaid_unit, counterpart, counterpart_type, country, activity, grade, amount_printed, award_printed, period_printed, doc_status, origin, status, settled_by)
row_countries(uid, country): one line per place a row names (country compared without regard to case)
pages(doc_id, page, source, text): the text of every page; a page can have a text-layer line and an OCR line
rows_fts, pages_fts: full-text search: SELECT uid FROM rows_fts WHERE rows_fts MATCH '"words"'; SELECT doc_id, page FROM pages_fts WHERE pages_fts MATCH '"words"'
rows_cited: view: each row with its document's title_on_usaid_gov, address_on_usaid_gov, type_on_usaid_gov and grade_in_words (paid for, done, proposed, discussed)
rows_excluded: rows kept off the table (same columns as rows)
awards, awards_checked_against_usaspending: award numbers the documents print, with their records on USAspending.gov
activity_codes(code, meaning): what each value of rows.activity means; about(key, value): version, counts, licence, limits, how_to_answer
Every CREATE statement with a comment on each column: schema.sql; every field: FIELDS.md
```

## Six example queries
Each result was produced by running the SQL on `usaid_files.sqlite` when this release was built: a header line, the first lines, the number of rows.

### 1. Search the rows for words
```sql
SELECT c.uid, c.title_on_usaid_gov, c.page, c.grade_in_words, c.quote
FROM rows_fts JOIN rows_cited c ON c.uid = rows_fts.uid
WHERE rows_fts MATCH '"youtube"'
ORDER BY c.doc_id, c.page, c.uid;
```
```text
uid | title_on_usaid_gov | page | grade_in_words | quote
x1_02-210 | Justification Language for Information Integrity and Resilience | 1 | paid for | With OTI support, local media and civil society partners in Moldova are incorporating political and social themes into their reporting (especially anti-war messaging) and expanding their Russian
x1_03-132 | AID Meeting with You Tube CEO at Davos | 1 | proposed | Apologies for last minute ask, but it’s looking like A/AID will likely have a bilat with You Tube CEO on the side lines of Davos. A key topic will be helping our partner content creators and supporting civic engagement in USAID partner countries overseas, thinking also 2024 being the year of many elections that we are tracking in USAID partner countries.
x1_03-239 | IR Council Briefing Slides | 14 | paid for | Kenya Food Security Digital Ad Pilot Total budgeted ad buys: $20,000 Projected reach: 30.5 million impressions (opportunity to see)
(134 rows; the first 3 shown)
```

### 2. Rows for a place
```sql
SELECT r.uid, r.doc_id, r.page, r.grade, r.what
FROM rows r JOIN row_countries c ON c.uid = r.uid
WHERE c.country = 'Georgia'
ORDER BY r.doc_id, r.page, r.uid;
```
```text
uid | doc_id | page | grade | what
x1_01-048 | batch-2-011 | 10 | A_funded | USAID began implementing Transform, a $6 million five-year activity on technology-facilitated gender-based violence against women in politics and public life, piloting in Georgia, Guatemala and Kenya.
x1_01-114 | batch-2-018 | 3 | A_funded | USAID's Georgia Information Integrity Program works with local stakeholders and supports a network of organizations countering disinformation in Georgia.
x1_02-007 | batch-2-024 | 1 | C_proposed | The IRC Communications Working Group proposes communications campaigns in three pilot countries, chosen from 17, to raise audience awareness of USAID programming and improve USAID's reputation where disinformation threatens it.
(150 rows; the first 3 shown)
```

### 3. Rows by grade and kind of activity
```sql
SELECT uid, title_on_usaid_gov, page, what
FROM rows_cited
WHERE grade = 'A_funded' AND activity = 'media_literacy'
ORDER BY doc_id, page, uid;
```
```text
uid | title_on_usaid_gov | page | what
x1_02-202 | Justification Language for Information Integrity and Resilience | 1 | OTI delivers media literacy training for community leaders on spotting and responding to disinformation and hate speech.
x1_03-084 | Information Integrity in the Sahel | 6 | USAID/Mali ran a six-month pilot of radio and digital campaigns to increase media literacy.
x1_03-165 | Deputies Committee Briefer: USG Efforts to Counter Information Manipulation | 16 | USAID funds a stand-alone media literacy program in Indonesia.
(101 rows; the first 3 shown)
```

### 4. The page behind a row
```sql
SELECT p.doc_id, p.page, p.source, substr(p.text, 1, 300) AS start_of_page
FROM rows r JOIN pages p ON p.doc_id = r.doc_id AND p.page = r.page
WHERE r.uid = 'x1_02-218'
ORDER BY p.source;
```
```text
doc_id | page | source | start_of_page
batch-2-037 | 3 | text layer | the radio call-in format, conflict-sensitive programming, and PVE. Following the broadcasts,
interactive sessions were held for listeners to contribute to the discussion on the best ways to
promote social cohesion and resolve conflict.

Training and networking media professionals to do fact-checking
(1 row)
```

### 5. Search every page for words
```sql
SELECT pages_fts.doc_id, pages_fts.page, snippet(pages_fts, 3, '[', ']', ' ... ', 10) AS passage
FROM pages_fts
WHERE pages_fts MATCH '"information integrity"'
ORDER BY rank
LIMIT 3;
```
```text
doc_id | page | passage
batch-2-211 | 2 | The USAID [Information Integrity] Framework will aim to ensure all ... 
batch-2-133 | 1 |  ... Approve the creation of an [information integrity] and resilience position ... 
batch-2-030 | 2 |  ... Agency Guidance on [Information Integrity] and
             Resilience
      Tab 2—Department ... 
(3 rows)
```

### 6. One document and its rows
```sql
SELECT d.id, d.title_on_usaid_gov, d.pages, d.address_on_usaid_gov, r.uid, r.page, r.grade
FROM documents d JOIN rows r ON r.doc_id = d.id
WHERE d.id = 'batch-2-002'
ORDER BY r.page, r.uid;
```
```text
id | title_on_usaid_gov | pages | address_on_usaid_gov | uid | page | grade
batch-2-002 | Next Steps on the Information Resilience Council | 1 | https://www.usaid.gov/files/Re_%20Next%20steps%20on%20the%20Information%20Resilience%20Council.pdf | x1_01-010 | 1 | B_done
batch-2-002 | Next Steps on the Information Resilience Council | 1 | https://www.usaid.gov/files/Re_%20Next%20steps%20on%20the%20Information%20Resilience%20Council.pdf | x1_01-011 | 1 | B_done
(2 rows)
```

More worked questions: `QUERY.md`.

## Rules for answers
You are answering from the USAID Files database: the 459 files that usaid.gov posted as the "USAID Files" in November and December 2026, with the text of every page and one row for each thing a document shows USAID (or a party it funds) doing, paying for, asking for or proposing.
1. Answer only from this database. If it has nothing on the question, say so. Do not fill gaps from memory.
2. Search `rows` first (full-text search `rows_fts`, or filter by `row_countries.country`, `grade`, `activity`), then read the page in `pages` for context. For a word or name that may not be in any row, search `pages_fts`.
3. Quote the `quote` exactly and cite every claim: the document's title, the page, the row's `uid`, and the document's address on usaid.gov (view `rows_cited`).
4. Say how firmly the document shows it, from `grade`: paid for (the document shows USAID funding or presents the work as USAID's own program), done (shown done or under way, no funding shown), proposed (a plan, draft, recommendation or funding request), discussed (raised or briefed, no USAID action shown). Never describe a proposal as something that happened.
5. A row says what one document shows. The same program appears in many documents, so a count of rows is not a count of programs; do not add up amounts.
6. The administration chose which files to post. Nothing here is a share of USAID's work or budget, and the rows are not a complete list of what the documents contain.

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

## Limits
1. The administration chose which files to post: nothing here is a share of USAID's work or budget, and nothing here shows what was not posted.
2. AI readers wrote and checked the rows under written contracts (method/contracts/); the rows are not a complete list of what the documents show, so search the page text too.
3. A grade says what one document shows, not whether something happened: a draft or proposal is graded proposed even where another document shows it was done.
4. The 3 videos are not in the repository (too large); their machine transcripts are in the page text.
5. Words a page shows struck through are marked ~~...~~ only on the 1021 pages read by OCR; on pages with a text layer a struck word looks like any other (README, Limits).
