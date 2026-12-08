-- usaid_files.sqlite: every CREATE statement, a comment line before each column (notes as in FIELDS.md)
--
-- How to query this database:
-- - Search the rows: write the search table's own name before MATCH (rows_fts MATCH, not an alias), put every word or phrase in double quotes inside the single quotes, and join them with OR (or AND, NOT):
-- SELECT c.uid, c.title_on_usaid_gov, c.page, c.grade_in_words, c.quote, c.address_on_usaid_gov FROM rows_fts JOIN rows_cited c ON c.uid = rows_fts.uid WHERE rows_fts MATCH '"facebook" OR "meta"' ORDER BY c.doc_id, c.page, c.uid;
-- - A figure or a word with a sign in it goes in double quotes the same way:
-- SELECT c.uid, c.title_on_usaid_gov, c.page, c.grade_in_words, c.amount_printed, c.quote FROM rows_fts JOIN rows_cited c ON c.uid = rows_fts.uid WHERE rows_fts MATCH '"$3 million"' ORDER BY c.doc_id, c.page, c.uid;
-- - Search the text of every page, with the words around each hit (this also finds words that stand in no row):
-- SELECT pages_fts.doc_id, pages_fts.page, snippet(pages_fts, 3, '[', ']', ' ... ', 12) AS passage FROM pages_fts WHERE pages_fts MATCH '"media literacy"' ORDER BY rank LIMIT 20;
-- - Rows for a place (places as the documents print them; COLLATE NOCASE ignores case):
-- SELECT c.uid, c.title_on_usaid_gov, c.page, c.grade_in_words, c.what, c.quote FROM row_countries rc JOIN rows_cited c ON c.uid = rc.uid WHERE rc.country = 'kenya' COLLATE NOCASE ORDER BY c.doc_id, c.page, c.uid;
-- - All rows of one document:
-- SELECT uid, page, grade_in_words, what, quote, quote2_page, quote2 FROM rows_cited WHERE doc_id = 'batch-2-001' ORDER BY page, uid;
-- - What the activity codes mean:
-- SELECT code, meaning FROM activity_codes ORDER BY code;
-- - The view rows_cited has the columns: uid, doc_id, title_on_usaid_gov, page, grade_in_words, grade, what, quote, quote2_page, quote2, actor, usaid_unit, counterpart, counterpart_type, country, activity, amount_printed, award_printed, period_printed, doc_status, address_on_usaid_gov, type_on_usaid_gov. The document's address on usaid.gov is the column address_on_usaid_gov and its title title_on_usaid_gov, the same names as in the table documents.
-- - The table activity_codes has the columns: code, meaning.
-- - Inside MATCH, put every word or phrase in double quotes: signs such as $, - or ' break an unquoted search. A ' inside the SQL string is written twice.
-- - amount_printed is text exactly as the document prints it; it can hold two figures; never sort or sum it.
-- - A page read both from its text layer and by OCR has two lines in pages (column source).
-- - There is no table of distinct programs: one program appears in many rows and documents. The analysis repository https://github.com/kevinnbass/usaid-files-analysis groups the rows that meet its six tests into activities.
-- - With no sqlite3 program, Python's sqlite3 module does the same: import sqlite3; con = sqlite3.connect("usaid_files.sqlite"); print(con.execute("SELECT code, meaning FROM activity_codes ORDER BY code").fetchall())

CREATE TABLE documents (
  -- the document's id: its text is text/<id>.txt and its card index/doc/<id>.md
  id TEXT PRIMARY KEY,
  -- which of the two postings on usaid.gov (1 or 2)
  batch INTEGER,
  -- the title as usaid.gov lists it
  title_on_usaid_gov TEXT,
  -- the type as usaid.gov lists it (Email, Document, Presentation ...)
  type_on_usaid_gov TEXT,
  -- the file's name on usaid.gov
  filename TEXT,
  -- the file's address on usaid.gov
  address_on_usaid_gov TEXT,
  -- size of the file
  bytes INTEGER,
  -- SHA-256 of the file
  sha256 TEXT,
  -- how the file was shown to be usaid.gov's (proof/verification.tsv)
  proof_of_copy TEXT,
  -- pages of the document; empty for a video (its ten-minute transcript segments are lines of `pages`)
  pages INTEGER,
  -- pages whose text layer is long enough to use (the rule: FIELDS.md, documents.tsv)
  pages_with_text_layer INTEGER,
  -- the other pages (`pages` minus `pages_with_text_layer`), whose text layer is too short to use; not every one has an OCR line in `pages` (FIELDS.md, documents.tsv, gives the counts)
  pages_read_by_ocr INTEGER,
  -- a few words on what the document is, written by the first reader
  what_the_document_is TEXT,
  -- how many rows of `rows` the document has
  rows INTEGER,
  -- path of the file in this repository; empty for the videos (over the size limit) or where originals were not included
  file_in_this_repository TEXT,
  -- path of the text of every page
  text_in_this_repository TEXT
);

CREATE TABLE rows (
  -- the row's id, by the reader that wrote it: `x1_..` first reader; `x2_..` second reader; `x2b_..` second reader (a re-run of the audit); `r1_..` third reader
  uid TEXT PRIMARY KEY,
  -- the document (`documents.tsv`) and the page whose marker precedes the quotation in `text/<doc_id>.txt`
  doc_id TEXT,
  -- the document (`documents.tsv`) and the page whose marker precedes the quotation in `text/<doc_id>.txt`
  page INTEGER,
  -- words copied exactly from that page
  quote TEXT,
  -- an optional second span on the same or another page
  quote2_page INTEGER,
  -- an optional second span on the same or another page
  quote2 TEXT,
  -- one plain sentence: who did or would do what, with whom, where
  what TEXT,
  -- `usaid`, `usaid_funded` (a party the document says USAID funds acts), `usaid_with_usg`
  actor TEXT,
  -- as the reader named them, mostly in the document's words (a unit may be given by its abbreviation or the name of its office; `country` can be `global`, or `United States` where the document says the activity concerns it, as the contract allows); in this table 495 of the 2882 rows with a `usaid_unit` hold a name (a part between `;`) that the text of the row's document in `text/` does not contain, compared without regard to case or line breaks
  usaid_unit TEXT,
  -- as the reader named them, mostly in the document's words (a unit may be given by its abbreviation or the name of its office; `country` can be `global`, or `United States` where the document says the activity concerns it, as the contract allows); in this table 67 of the 2085 rows with a `counterpart` hold a name (a part between `;`) that the text of the row's document in `text/` does not contain, compared without regard to case or line breaks
  counterpart TEXT,
  -- the kind of counterpart: a category the reader chose from the contract's fixed list, not words of the document; the values found in this table: `implementer_or_grantee`, `platform_company`, `us_agency`, `other`, `research_or_university`, `multilateral_or_donor`, `foreign_government`, `media_outlet`, or empty (no category given)
  counterpart_type TEXT,
  -- as the reader named them, mostly in the document's words (a unit may be given by its abbreviation or the name of its office; `country` can be `global`, or `United States` where the document says the activity concerns it, as the contract allows); in this table 59 of the 2146 rows with a `country` hold a name (a part between `;`) that the text of the row's document in `text/` does not contain, compared without regard to case or line breaks
  country TEXT,
  -- one activity code (list in the contract)
  activity TEXT,
  -- `A_funded` (paid for), `B_done` (done), `C_proposed` (proposed), `D_discussed` (discussed): what the document shows
  grade TEXT,
  -- exactly as printed
  amount_printed TEXT,
  -- exactly as printed
  award_printed TEXT,
  -- exactly as printed
  period_printed TEXT,
  -- `final`, `draft`, `unknown`
  doc_status TEXT,
  -- which reader wrote the row: `first reader`, `second reader`, `third reader`
  origin TEXT,
  -- how the row was settled: `confirmed by the second reader`, `accepted by the third reader`, `corrected at the final check`, `corrected by the third reader`, `rejected by the third reader`, `accepted at the third reading`, `upheld by the third reader`, `accepted by the supervisor`, `withdrawn at the final check`
  status TEXT,
  -- who settled the row: `x2_..`, a lane of the second reader; `x2b_..`, a re-run of such a lane; `x3_..`, a lane of the referee; `r1a, r2`, the two auditors of the third reading; `supervisor`, the compiler
  settled_by TEXT
);

CREATE TABLE row_countries (
  -- the row (`rows.uid`)
  uid TEXT NOT NULL,
  -- one place of the row's `country`, split on `;` and trimmed, as printed (compared without regard to case); rows with an empty `country` have no line
  country TEXT NOT NULL COLLATE NOCASE
);

CREATE TABLE rows_excluded (
  -- the row's id, by the reader that wrote it: `x1_..` first reader; `x2_..` second reader; `x2b_..` second reader (a re-run of the audit); `r1_..` third reader
  uid TEXT,
  -- the document (`documents.tsv`) and the page whose marker precedes the quotation in `text/<doc_id>.txt`
  doc_id TEXT,
  -- the document (`documents.tsv`) and the page whose marker precedes the quotation in `text/<doc_id>.txt`
  page INTEGER,
  -- words copied exactly from that page
  quote TEXT,
  -- an optional second span on the same or another page
  quote2_page INTEGER,
  -- an optional second span on the same or another page
  quote2 TEXT,
  -- one plain sentence: who did or would do what, with whom, where
  what TEXT,
  -- `usaid`, `usaid_funded` (a party the document says USAID funds acts), `usaid_with_usg`
  actor TEXT,
  -- as the reader named them, mostly in the document's words (a unit may be given by its abbreviation or the name of its office; `country` can be `global`, or `United States` where the document says the activity concerns it, as the contract allows); in this table 2 of the 41 rows with a `usaid_unit` hold a name (a part between `;`) that the text of the row's document in `text/` does not contain, compared without regard to case or line breaks
  usaid_unit TEXT,
  -- as the reader named them, mostly in the document's words (a unit may be given by its abbreviation or the name of its office; `country` can be `global`, or `United States` where the document says the activity concerns it, as the contract allows); in this table 0 of the 20 rows with a `counterpart` hold a name (a part between `;`) that the text of the row's document in `text/` does not contain, compared without regard to case or line breaks
  counterpart TEXT,
  -- the kind of counterpart: a category the reader chose from the contract's fixed list, not words of the document; the values found in this table: `implementer_or_grantee`, `platform_company`, `us_agency`, `other`, `foreign_government`, `media_outlet`, or empty (no category given; then the row names no counterpart either)
  counterpart_type TEXT,
  -- as the reader named them, mostly in the document's words (a unit may be given by its abbreviation or the name of its office; `country` can be `global`, or `United States` where the document says the activity concerns it, as the contract allows); in this table 0 of the 27 rows with a `country` hold a name (a part between `;`) that the text of the row's document in `text/` does not contain, compared without regard to case or line breaks
  country TEXT,
  -- one activity code (list in the contract)
  activity TEXT,
  -- `A_funded` (paid for), `B_done` (done), `C_proposed` (proposed), `D_discussed` (discussed): what the document shows
  grade TEXT,
  -- exactly as printed
  amount_printed TEXT,
  -- exactly as printed
  award_printed TEXT,
  -- exactly as printed
  period_printed TEXT,
  -- `final`, `draft`, `unknown`
  doc_status TEXT,
  -- which reader wrote the row: `first reader`, `second reader`, `third reader`
  origin TEXT,
  -- how the row was settled: `confirmed by the second reader`, `accepted by the third reader`, `corrected at the final check`, `corrected by the third reader`, `rejected by the third reader`, `accepted at the third reading`, `upheld by the third reader`, `accepted by the supervisor`, `withdrawn at the final check`
  status TEXT,
  -- who settled the row: `x2_..`, a lane of the second reader; `x2b_..`, a re-run of such a lane; `x3_..`, a lane of the referee; `r1a, r2`, the two auditors of the third reading; `supervisor`, the compiler
  settled_by TEXT
);

CREATE TABLE pages (
  -- the document (`documents.id`)
  doc_id TEXT NOT NULL,
  -- the page number of the marker line `===== page N [source] =====` in text/<doc_id>.txt
  page INTEGER NOT NULL,
  -- where the words came from (the bracket of the marker): text layer, OCR of page image, machine transcript of video segment, spreadsheet sheet; a page can have both a text layer and an OCR line
  source TEXT NOT NULL,
  -- the words of the page exactly as in text/<doc_id>.txt, from after its marker line to the next marker
  text TEXT NOT NULL
);

CREATE TABLE awards (
  -- an award or contract number as the documents print it
  award_id TEXT,
  -- how many rows print it in `award_printed` as a whole word, hyphens ignored; a number printed with a suffix (such as -03) is not counted, and the cell is empty when no row prints it so
  rows_citing_it INTEGER,
  -- recipient on USAspending.gov
  recipient TEXT,
  -- kind of award on USAspending.gov
  type TEXT,
  -- start of the award on USAspending.gov
  start TEXT,
  -- end of the award on USAspending.gov
  end TEXT,
  -- total obligated over the whole award on USAspending.gov (US dollars; not the amount of any one activity)
  total_obligation_whole_award REAL,
  -- the award's description on USAspending.gov
  description TEXT,
  -- where the project saved the USAspending.gov record (not included in this repository)
  regulator_record_saved TEXT
);

CREATE TABLE awards_checked_against_usaspending (
  -- an award or contract number as the documents print it
  award_id TEXT,
  -- the award's key on USAspending.gov
  unique_key TEXT,
  -- whether the USAspending.gov record was found and saved
  status TEXT,
  -- recipient on USAspending.gov
  recipient TEXT,
  -- kind of award on USAspending.gov
  type TEXT,
  -- start of the award on USAspending.gov
  start TEXT,
  -- end of the award on USAspending.gov
  end TEXT,
  -- total obligated over the whole award on USAspending.gov (US dollars)
  total_obligation REAL,
  -- total paid out over the whole award on USAspending.gov (US dollars)
  total_outlay REAL,
  -- the same total read from a second copy of USAspending.gov data, for comparison
  lake_total_field REAL,
  -- whether the two totals agree
  agrees TEXT,
  -- the award's description on USAspending.gov
  description TEXT,
  -- where the project saved the USAspending.gov record (not included in this repository)
  saved TEXT
);

CREATE TABLE activity_codes (
  -- an activity code of `rows.activity`
  code TEXT PRIMARY KEY,
  -- its meaning in the reading contract (method/contracts/COMMON_extract_v1.md)
  meaning TEXT
);

CREATE TABLE about (
  -- what the line gives (version, counts, licence, limits, how_to_answer, tables)
  key TEXT PRIMARY KEY,
  -- the text or number
  value TEXT
);

CREATE INDEX rows_doc_id ON rows(doc_id);

CREATE INDEX rows_grade ON rows(grade);

CREATE INDEX rows_activity ON rows(activity);

CREATE INDEX row_countries_country ON row_countries(country);

CREATE INDEX row_countries_uid ON row_countries(uid);

CREATE INDEX pages_doc_page ON pages(doc_id, page);

-- full-text search over rows (joined back by uid; reads its text from `rows`): WHERE rows_fts MATCH 'words'. Private-use characters U+F0A0, U+F0A1, U+F0A7, U+F0B7, U+F0D8, U+F0FC (bullets of symbol fonts) count as spaces.
CREATE VIRTUAL TABLE rows_fts USING fts5(uid UNINDEXED, what, quote, quote2, counterpart, usaid_unit, country, content='rows', content_rowid='rowid', tokenize="porter unicode61 separators ''");

-- full-text search over the text of every page (joined back by doc_id and page; reads its text from `pages`). Private-use characters U+F0A0, U+F0A1, U+F0A7, U+F0B7, U+F0D8, U+F0FC (bullets of symbol fonts) count as spaces.
CREATE VIRTUAL TABLE pages_fts USING fts5(doc_id UNINDEXED, page UNINDEXED, source UNINDEXED, text, content='pages', content_rowid='rowid', tokenize="porter unicode61 separators ''");

-- each row with its document's title and address on usaid.gov (the same column names as in documents) and the grade in words
-- (paid for, done, proposed, discussed)
CREATE VIEW rows_cited AS SELECT
  r.uid,
  r.doc_id,
  d.title_on_usaid_gov,
  r.page,
  CASE r.grade WHEN 'A_funded' THEN 'paid for' WHEN 'B_done' THEN 'done' WHEN 'C_proposed' THEN 'proposed' WHEN 'D_discussed' THEN 'discussed' ELSE r.grade END AS grade_in_words,
  r.grade,
  r.what,
  r.quote,
  r.quote2_page,
  r.quote2,
  r.actor,
  r.usaid_unit,
  r.counterpart,
  r.counterpart_type,
  r.country,
  r.activity,
  r.amount_printed,
  r.award_printed,
  r.period_printed,
  r.doc_status,
  d.address_on_usaid_gov,
  d.type_on_usaid_gov
FROM rows r JOIN documents d ON d.id = r.doc_id;

