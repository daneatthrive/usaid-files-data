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
