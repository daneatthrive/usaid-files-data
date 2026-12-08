# Changes

## v1.2 (2026-12-08)
- README.md corrected after an independent check of every statement of the published text against the tables (the statements it found
  not to hold, the figures planted to test it left out, are in the analysis repository's `method/checks/readme_check_findings.tsv`, with
  their dispositions in `readme_check_dispositions.tsv` there): the opening (the
  rows are what the readers found the documents to show; which files are here and which are only listed; the pages whose embedded
  image was read apart), the line on `text/` (page texts and distinct pages), steps 1 and 3 to 6 of "How the rows were made and
  checked" (the rows the second reader added and how many stood after the referee; the planted faults of the first audit and of its
  re-run, counted apart; that the lane was told some rows were altered, not which; that the referee also took every added row; the
  page-image check now covers second quotations too), and the struck-text limit (a stroke over less than the share of a word's width
  the method counts). In "Ask a chatbot about these files": the place lists hold only the rows that name a place, and the sentence on
  the chatbots' upload limits, of which this project has no record, is replaced. The three prompts and the six rules are unchanged.
- Then a second check of the corrected texts (2026-12-08; lane wave rc2 in `method/models.tsv`; its findings and their dispositions
  are in the analysis repository's `method/checks/readme_check2_findings.tsv` and `readme_check2_dispositions.tsv`). README.md: step 2
  names, besides the model of the reading lanes, the compiler's session and the OCR and transcript model (`method/models.tsv`); step 6
  counts the quotations that stand only in OCR text on one base (128: 98 first, 30 second) and says
  what the other comparisons were; Limits, 3 counts the hidden passages as lane entries and as distinct passages; a new limit 7 says
  where the keys of the planted faults and of the hidden passages are and that the lane folders and the readers' own reports are kept
  by the author outside the two repositories. FIELDS.md (and the column notes of `usaid_files.sqlite` and `schema.sql`): which fields the reading
  contract defines and which the project added; `counterpart_type` is a category of the contract's list, not words of the
  document; `status` says how a row was settled and `settled_by` who settled it; `pages` is empty for the videos; how many of the
  pages counted in `pages_read_by_ocr` have an OCR text; `rows_citing_it` counts the rows that print the award number as a whole
  word. `llms.txt`: the sentence on the word index now says that a two-letter file can point on to files named by the first three
  or four letters, and its example names the whole chain of files.
- Then a third check (2026-12-08; lane wave rc3 in `method/models.tsv`; its findings and their dispositions are in the analysis
  repository's `method/checks/readme_check3_findings.tsv` and `readme_check3_dispositions.tsv`). README.md, limit 7: the keys and scores
  of the first audit and its re-run, of the referee and of the hidden passages are in the analysis repository's `method/keys/`, with
  the command that recounts each count stated here; steps 3 and 4 and limit 3 say so. FIELDS.md (and the column notes of `usaid_files.sqlite` and
  `schema.sql`): `usaid_unit`, `counterpart` and `country` are as the reader named them, mostly in the document's words, with the
  names that the document's text does not contain counted for each file (and each table); the values of `counterpart_type` are given
  for each file (and each table). `llms.txt`, `index/words.md` and the head of every file of `index/words/`: a word that is neither
  listed nor named as too common to list does not appear in the text of any page only if it has at least 3 letters or digits
  (shorter words, and words on more than 400 pages, are not listed).
- Released before its last check: the statements of this release that were changed after the third check were
  still with an independent reader when the release went out (2026-12-08). What that check finds, with a disposition for each
  finding, enters the next release.
- `method/models.tsv` now lists every reader and checker of the project (see the analysis repository's CHANGES, v1.3).
- `method/scripts/make_pagecheck_quote2.py` and `score_pagecheck_quote2.py` added: the page-image check of second quotations
  (its table names the tests, so it is in the analysis repository).
- No document, page text or row changed.

## v1.1 (2026-12-07)
- Added, for asking a chatbot or a coding agent about the files: `usaid_files.sqlite` (documents, rows, the text of every page,
  full-text search), `rows.csv`, `documents.csv`, `schema.sql`, `INDEX.md` and `index/` (small pages a browsing chatbot can fetch:
  one card per document, lists by country and by kind of activity), `llms.txt`, `AGENTS.md`, `QUERY.md` (worked questions), and
  a first README section with copy-paste prompts. Every added file is generated from the files of v1.0.
- No document, page text or row changed.

## v1.0 (2026-12-07)
- First release.
