# Worked questions

Each question has its SQL and the first lines of the real result, produced by running the SQL on `usaid_files.sqlite` when this
release was built (`method/scripts/check_query_layer.py` runs every one again and compares). A result shows a header line, at most
a few lines, and the number of rows. Places are as the documents print them; `row_countries.country` compares without regard to case.
Rules for answers: `SELECT value FROM about WHERE key = 'how_to_answer';` (also in `llms.txt` and `AGENTS.md`).

## 1. How many documents, pages and rows are there?
```sql
SELECT (SELECT count(*) FROM documents) AS documents,
       (SELECT count(*) FROM pages) AS pages,
       (SELECT count(*) FROM rows) AS rows;
```
```text
documents | pages | rows
459 | 3831 | 4491
(1 row)
```

## 2. What kinds of documents are they?
The type is the one usaid.gov lists.
```sql
SELECT type_on_usaid_gov, count(*) AS documents
FROM documents
GROUP BY type_on_usaid_gov
ORDER BY documents DESC, type_on_usaid_gov;
```
```text
type_on_usaid_gov | documents
Email | 231
Document | 101
Presentation | 23
Briefing | 20
Chat log | 14
Information memo | 9
Report | 9
Meeting notes | 8
(24 rows; the first 8 shown)
```

## 3. How many rows are there of each grade?
Grades in words: `A_funded` paid for, `B_done` done, `C_proposed` proposed, `D_discussed` discussed. Also in pandas below.
```sql
SELECT grade, count(*) AS rows
FROM rows
GROUP BY grade
ORDER BY grade;
```
```text
grade | rows
A_funded | 1280
B_done | 1438
C_proposed | 1606
D_discussed | 167
(4 rows)
```

## 4. What do the files say about Facebook or Meta?
Full-text search over the rows (the search table's own name before MATCH; each word in double quotes); `rows_cited` adds the title, the address on usaid.gov and the grade in words.
```sql
SELECT c.uid, c.title_on_usaid_gov, c.page, c.grade_in_words, c.quote
FROM rows_fts JOIN rows_cited c ON c.uid = rows_fts.uid
WHERE rows_fts MATCH '"facebook" OR "meta"'
ORDER BY c.doc_id, c.page, c.uid;
```
```text
uid | title_on_usaid_gov | page | grade_in_words | quote
x1_01-061 | Briefer: Disinformation Spotlight Meeting | 12 | done | The CDDRO recently met with Meta’s head for Central and Eastern Europe to discuss information manipulation challenges in Moldova and Slovakia ahead of elections.
x1_01-062 | Briefer: Disinformation Spotlight Meeting | 12 | done | We are also in discussions with Zoom, Cloudflare, Meta, Microsoft, and Google to support ADD.
x1_01-094 | Briefer: Administrator Power’s Remarks for a Senior-Level IRC Meeting (Final) | 4 | paid for | In fall 2022 through early 2023, USAID conducted a Facebook ad buy pilot campaign in Kenya to raise awareness of the Agency’s food-security efforts as a way to counter information manipulation on the source of the food-security crisis.
(436 rows; the first 3 shown)
```

## 5. Which documents mention TikTok, on how many pages?
Searches the text of every page, so it also finds passages that are in no row.
```sql
SELECT pages_fts.doc_id, d.title_on_usaid_gov, count(DISTINCT pages_fts.page) AS pages
FROM pages_fts JOIN documents d ON d.id = pages_fts.doc_id
WHERE pages_fts MATCH '"tiktok"'
GROUP BY pages_fts.doc_id
ORDER BY pages DESC, pages_fts.doc_id;
```
```text
doc_id | title_on_usaid_gov | pages
publication-003 | Information Memo: USAID’s Response to Disinformation Across Bureaus | 4
publication-049 | USAID Disinformation Primer | 3
publication-108 | FROM USAID Tech HR Defenders Mapping Spreadsheet WORKING DRAFT (1) | 3
publication-242 | Tech HR Defenders Mapping Spreadsheet WORKING DRAFT | 3
batch-2-153 | Primer: Regional Best Practices | 2
(14 rows; the first 5 shown)
```

## 6. What do the files show about the Information Resilience Council?
A phrase in double quotes inside the single-quoted search. The rows themselves: select `c.uid, c.title_on_usaid_gov, c.page, c.quote` instead. Rows count mentions, not programs.
```sql
SELECT c.grade_in_words, count(*) AS rows, count(DISTINCT c.doc_id) AS documents
FROM rows_fts JOIN rows_cited c ON c.uid = rows_fts.uid
WHERE rows_fts MATCH '"information resilience council"'
GROUP BY c.grade_in_words
ORDER BY rows DESC;
```
```text
grade_in_words | rows | documents
done | 101 | 78
proposed | 56 | 33
paid for | 4 | 4
(3 rows)
```

## 7. Which places have the most rows?
Places as the documents print them; a row can name several. `global` means the document says the work is global.
```sql
SELECT country, count(*) AS rows
FROM row_countries
GROUP BY country
ORDER BY rows DESC, country
LIMIT 10;
```
```text
country | rows
Ukraine | 231
Serbia | 186
Georgia | 150
Kenya | 136
global | 131
Moldova | 108
Indonesia | 101
Libya | 99
Nepal | 90
Philippines | 71
(10 rows)
```

## 8. What kinds of activity do the rows for Ukraine record?
Meanings of the codes: `SELECT * FROM activity_codes;`.
```sql
SELECT r.activity, count(*) AS rows
FROM rows r JOIN row_countries c ON c.uid = r.uid
WHERE c.country = 'Ukraine'
GROUP BY r.activity
ORDER BY rows DESC, r.activity;
```
```text
activity | rows
media_development | 67
counter_messaging | 33
research_analysis | 23
platform_policy_engagement | 20
speech_monitoring | 16
law_or_regulation_support | 15
media_literacy | 15
other | 13
(17 rows; the first 8 shown)
```

## 9. What amounts are printed for Serbia?
Amounts exactly as printed. The same program appears in several documents, so these are not to be added up.
```sql
SELECT r.uid, r.doc_id, r.page, r.amount_printed, r.what
FROM rows r JOIN row_countries c ON c.uid = r.uid
WHERE c.country = 'Serbia' AND r.amount_printed != ''
ORDER BY r.doc_id, r.page, r.uid;
```
```text
uid | doc_id | page | amount_printed | what
x1_01-069 | batch-2-011 | 12 | $12 million | USAID's DRG plans $12 million in ADD field allowances for eight Missions once FY 2022 funding arrives.
x1_04-063 | batch-2-069 | 27 | $12 million | DRG planned to provide $12 million in FY 2022 Advancing Digital Democracy field allowances to Missions.
x1_05-015 | batch-2-089 | 12 | $6 K a year | USAID/Serbia spends about $6,000 a year on media monitoring by a local firm.
x1_05-074 | batch-2-092 | 4 | $12 million | DRG planned to provide $12 million in Advancing Digital Democracy field allowances to eight missions.
x1_05-115 | batch-2-095 | 2 | $299,000 | Under the Information Resilience Council's priority, USAID's Front Office invested $299,000 and missions in Kenya, Serbia, Nepal and the Solomon Islands ran reputation-building communications campaigns.
(25 rows; the first 5 shown)
```

## 10. Which proposals concern Kenya?
Proposals only: `grade = 'C_proposed'`. Also in pandas below.
```sql
SELECT r.uid, r.doc_id, r.page, r.what
FROM rows r JOIN row_countries c ON c.uid = r.uid
WHERE c.country = 'Kenya' AND r.grade = 'C_proposed'
ORDER BY r.doc_id, r.page, r.uid;
```
```text
uid | doc_id | page | what
x1_01-069 | batch-2-011 | 12 | USAID's DRG plans $12 million in ADD field allowances for eight Missions once FY 2022 funding arrives.
x1_02-075 | batch-2-027 | 3 | Plan to debrief the Asia Bureau Assistant Administrator on the Kenya pilot.
x1_03-003 | batch-2-040 | 1 | A USAID advisor plans to start the Kenya pilot and to draft, with the Africa Bureau, a note from the Deputy Administrator to the Kenya Mission Director.
(21 rows; the first 3 shown)
```

## 11. What is document batch-2-002?
```sql
SELECT id, title_on_usaid_gov, type_on_usaid_gov, pages, rows, what_the_document_is, address_on_usaid_gov
FROM documents
WHERE id = 'batch-2-002';
```
```text
id | title_on_usaid_gov | type_on_usaid_gov | pages | rows | what_the_document_is | address_on_usaid_gov
batch-2-002 | Next Steps on the Information Resilience Council | Email | 1 | 2 | email chain, USAID bureau leaders, after soft launch of Information Resilience Council, asking for staff | https://www.usaid.gov/files/Re_%20Next%20steps%20on%20the%20Information%20Resilience%20Council.pdf
(1 row)
```

## 12. What are all the rows of one document?
Also in pandas below.
```sql
SELECT uid, page, grade, what
FROM rows
WHERE doc_id = 'batch-2-001'
ORDER BY page, uid;
```
```text
uid | page | grade | what
x1_01-001 | 1 | C_proposed | USAID's CDDRO and staff from DDI, CPS, AFR and PPL were briefed to take part in an NSC-led interagency sub-IPC on information integrity and resilience.
x1_01-002 | 2 | D_discussed | USAID is examining ways to protect its own reputation, security, staff and partners from targeted MDM, alongside help to partner countries.
x2_01-a001 | 2 | C_proposed | USAID lists as a line of effort enhancing and expanding its programmatic approaches to understand the information environment and strengthen information resilience.
x1_01-003 | 3 | C_proposed | USAID lists as a line of effort establishing strategic communications guidance and rapid response mechanisms to address MDM risks.
x1_01-004 | 3 | C_proposed | USAID lists as a line of effort engagement with the interagency, Congress, digital platforms, implementing partners and civil society on MDM.
(11 rows; the first 5 shown)
```

## 13. Which organisations do the rows name most often?
The organisation USAID funds, asks or works with in the row, as printed.
```sql
SELECT counterpart, counterpart_type, count(*) AS rows
FROM rows
WHERE counterpart != ''
GROUP BY counterpart, counterpart_type
ORDER BY rows DESC, counterpart
LIMIT 10;
```
```text
counterpart | counterpart_type | rows
Meta | platform_company | 157
Internews | implementer_or_grantee | 82
Facebook | platform_company | 72
Google | platform_company | 63
YouTube | platform_company | 63
IREX | implementer_or_grantee | 48
NORC | research_or_university | 47
NSC | us_agency | 44
GEC | us_agency | 23
NORC at the University of Chicago | research_or_university | 23
(10 rows)
```

## 14. Which award numbers do the documents print, and what does USAspending.gov say about them?
Whole-award totals at USAspending.gov, not the amount of any one activity.
```sql
SELECT award_id, recipient, start, "end", total_obligation_whole_award, rows_citing_it
FROM awards
ORDER BY total_obligation_whole_award DESC, award_id;
```
```text
award_id | recipient | start | end | total_obligation_whole_award | rows_citing_it
72012118CA00001 | MISCELLANEOUS FOREIGN AWARDEES | 2018-10-01 | 2026-09-30 | 95125000.0 | 2
7200AA18F00019 | CHEMONICS INTERNATIONAL, INC. | 2018-09-05 | 2022-02-05 | 75307523.0 | 1
AIDOAAA1700032 | MISCELLANEOUS FOREIGN AWARDEES | 2017-09-27 | 2027-08-27 | 45108807.0 | 1
72012120C00003 | DOMESTIC AWARDEES (UNDISCLOSED) | 2020-07-01 | 2026-06-30 | 40147622.7 | 1
72026718LA00002 | CONSORTIUM FOR ELECTIONS & POLITICAL PROCESS STRENGTHENING | 2018-09-30 | 2023-09-29 | 25400000.0 | NULL
(34 rows; the first 5 shown)
```

## 15. What did USAID pay for or do with fact-checkers?
```sql
SELECT uid, title_on_usaid_gov, page, grade_in_words, what
FROM rows_cited
WHERE activity = 'fact_checking' AND grade IN ('A_funded', 'B_done')
ORDER BY doc_id, page, uid;
```
```text
uid | title_on_usaid_gov | page | grade_in_words | what
x1_02-218 | Justification Language for Information Integrity and Resilience | 3 | paid for | OTI partnered with FactSpace West Africa to train 40 journalists in northern Ghana on conflict reporting, hate speech, tracking mis/dis/malinformation and fact-checking tools.
x1_02-219 | Justification Language for Information Integrity and Resilience | 3 | paid for | USAID/OTI supported Fundamedios to run a fact-checking campaign on its Ecuador Chequea platform during the 2023 presidential elections, checking candidates' security plans and debates.
x1_03-087 | Information Integrity in the Sahel | 6 | paid for | USAID/Burkina Faso supports a coalition of local fact-checking organizations.
x1_03-193 | Deputies Committee Briefer: USG Efforts to Counter Information Manipulation | 19 | paid for | USAID supports Ethiopia's only fact-checking radio program, covering the Tigray conflict and elections.
x1_03-194 | Deputies Committee Briefer: USG Efforts to Counter Information Manipulation | 19 | paid for | USAID supported the Afghan news wire Pajhwok's fact-checking of stories on peace negotiations; Pajhwok also exposed social media outlets trafficking in false information.
(47 rows; the first 5 shown)
```

## 16. Which documents mention Internews?
```sql
SELECT pages_fts.doc_id, d.title_on_usaid_gov, count(DISTINCT pages_fts.page) AS pages
FROM pages_fts JOIN documents d ON d.id = pages_fts.doc_id
WHERE pages_fts MATCH '"internews"'
GROUP BY pages_fts.doc_id
ORDER BY pages DESC, pages_fts.doc_id;
```
```text
doc_id | title_on_usaid_gov | pages
publication-003 | Information Memo: USAID’s Response to Disinformation Across Bureaus | 16
publication-022 | Disinformation Activity Data Sheet | 11
publication-018 | DRG-KER II Program Review of Information Integrity and Resilience Activities | 10
publication-049 | USAID Disinformation Primer | 8
publication-041 | SA Resilience and Integrity Program Review, Draft Report | 7
(51 rows; the first 5 shown)
```

## 17. What does page 4 of batch-2-014 say?
The page text of a row's page, for context. `source` says whether the words are the text layer or an OCR reading.
```sql
SELECT doc_id, page, source, substr(text, 1, 400) AS first_400_characters
FROM pages
WHERE doc_id = 'batch-2-014' AND page = 4;
```
```text
doc_id | page | source | first_400_characters
batch-2-014 | 4 | text layer |    ●​ Providing surge and analytics support to Missions where information manipulation is
      starting to affect our ability to work in that country or region.
   ●​ Ensuring Missions have the appropriate staffing and funding that an increased focus on
      strategic communications requires.

Strategic Communications Campaigns
       As part of the broader communications strategy, LPA and DRG h
(1 row)
```

## 18. Where do the pages discuss media literacy? (full-text search with snippet())
`snippet()` shows the words around each hit, the hit in brackets; `ORDER BY rank` puts the best matches first.
```sql
SELECT pages_fts.doc_id, pages_fts.page, snippet(pages_fts, 3, '[', ']', ' ... ', 12) AS passage
FROM pages_fts
WHERE pages_fts MATCH '"media literacy"'
ORDER BY rank
LIMIT 5;
```
```text
doc_id | page | passage
publication-018 | 61 |  ... Prioritize testing and refining [media literacy] approaches. [Media literacy] and public
   education ... 
publication-018 | 98 | GS-10F-0033M / 7200AA18M00016, Tasking N088




Advancing [Media Literacy] (AML)

Name:                Advancing ... 
publication-018 | 126 | GS-10F-0033M / 7200AA18M00016, Tasking N088



                consortium network

            [Media Literacy] Activities, Continued ... 
publication-022 | 36 |  ... data suggests
Summary of Activity (under that exposure to [media literacy] content ... 
publication-018 | 52 |  ... There have also been innovations in the methods for delivering [media literacy] ... 
(5 rows)
```

## The same three questions in pandas, on rows.csv
Run in the repository's folder. `keep_default_na=False` keeps empty cells as empty text. (rows.csv is rows.tsv as CSV: white space inside
a cell is collapsed to single spaces.)

### How many rows are there of each grade?
```python
import pandas as pd
rows = pd.read_csv("rows.csv", keep_default_na=False)
for grade, n in rows["grade"].value_counts().sort_index().items():
    print(grade, n)
```
```text
A_funded 1280
B_done 1438
C_proposed 1606
D_discussed 167
```
### Which proposals concern Kenya?
```python
import pandas as pd
rows = pd.read_csv("rows.csv", keep_default_na=False)
places = rows.assign(place=rows["country"].str.split(";")).explode("place")
places["place"] = places["place"].str.strip()
hits = places[(places["place"].str.lower() == "kenya") & (places["grade"] == "C_proposed")]
print(len(hits))
for r in hits.sort_values(["doc_id", "page", "uid"]).head(3).itertuples():
    print(r.uid, r.doc_id, r.page, r.what)
```
```text
21
x1_01-069 batch-2-011 12 USAID's DRG plans $12 million in ADD field allowances for eight Missions once FY 2022 funding arrives.
x1_02-075 batch-2-027 3 Plan to debrief the Asia Bureau Assistant Administrator on the Kenya pilot.
x1_03-003 batch-2-040 1 A USAID advisor plans to start the Kenya pilot and to draft, with the Africa Bureau, a note from the Deputy Administrator to the Kenya Mission Director.
```
### What are all the rows of one document?
```python
import pandas as pd
rows = pd.read_csv("rows.csv", keep_default_na=False)
doc = rows[rows["doc_id"] == "batch-2-001"].sort_values(["page", "uid"])
print(len(doc))
for r in doc.head(3).itertuples():
    print(r.uid, r.page, r.grade, r.what)
```
```text
11
x1_01-001 1 C_proposed USAID's CDDRO and staff from DDI, CPS, AFR and PPL were briefed to take part in an NSC-led interagency sub-IPC on information integrity and resilience.
x1_01-002 2 D_discussed USAID is examining ways to protect its own reputation, security, staff and partners from targeted MDM, alongside help to partner countries.
x2_01-a001 2 C_proposed USAID lists as a line of effort enhancing and expanding its programmatic approaches to understand the information environment and strengthen information resilience.
```

## With the sqlite3 program
```sh
sqlite3 usaid_files.sqlite "SELECT activity, count(*) FROM rows GROUP BY activity ORDER BY count(*) DESC, activity;"
```
```text
internal_coordination|946
other|483
research_analysis|451
media_development|417
platform_policy_engagement|407
interagency_coordination|280
counter_messaging|260
civil_society_support|214
speech_monitoring|211
usaid_image_campaign|211
media_literacy|165
paid_promotion|127
fact_checking|79
platform_request|60
election_support|59
law_or_regulation_support|49
congress_or_us_public|46
political_actor_support|26
```
