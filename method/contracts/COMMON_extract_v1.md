# USAID Files: reading lane contract, release x1 (extract-v1, 2026-12-07)

You are one reading lane among about thirty. Each lane has its own documents; no document is shared. Your folder is the
folder this file's `BRIEF.md` names. You write only inside it. You launch no lane, use no web, no Grok, no OCR, contact
nobody, delete nothing, and never run from `~/.claude`. Everything you need is in `given/`.

## What the documents are
On 2026-11-24 and 2026-12-03 the administration posted 459 internal USAID records on usaid.gov under the title "USAID
Files": emails, chat logs, memos, briefers, slide decks, reports, three webinar recordings. Most concern USAID's work on
"mis/dis/malinformation" (MDM), "information integrity" and its Information Resilience Council (IRC), 2021 to 2024. The
release was selected by the people who posted it. Your job is not to judge USAID or the release. It is to write down,
row by row and checkably, **what each document shows USAID supported or did**, so that a later stage can count it.

## The texts you are given
`given/docs/<doc_id>.txt`, one file per document, listed in `given/docs_index.tsv`. Inside a file every page starts with a
marker line: `===== page N [text layer] =====` (the PDF's own text) or `===== page N [OCR of page image] =====` (a machine
reading of the page image; a page can have both; the OCR can misread a word). A video is given as a machine transcript,
one "page" per ten-minute segment. Read every page of every document you are given. Do not skim: one line in a long
email chain can be the only place an activity is named.

## What a row is
One row = one thing the document shows **USAID, or a party it says USAID funds or supports**, doing, paying for, asking
for, planning or proposing. Examples: a funded program or award; a grant to an organisation; a request to a platform
company about a post, page, account or policy; a monitoring or tracking effort; a messaging or advertising campaign; a
training; a council, guidance or tasking inside USAID; coordination with another agency; a proposal or funding request.
- One row per distinct activity per document. If the document names the same activity several times, write one row with
  the most specific passage. If one passage lists five programs, that is five rows.
- A table or data sheet of activities (one record per program) gives one row per record.
- What other parties did with no USAID role (a platform's own policy, a news article pasted into an email, another
  agency's program) is not a row. If USAID asked for it, paid for it, joined it or took credit for it, it is a row.
- Do not write rows about people. A person's name may appear only inside a quotation.

## Fields of a row (one JSON object per line in `rows.jsonl`; write each row as soon as you have it)
| field | content |
|---|---|
| `doc_id` | as in `docs_index.tsv` |
| `page` | the page number whose marker precedes the quotation |
| `quote` | words copied **exactly** from that page of the given text, 40 to 600 characters, one continuous span, the span that best shows the activity. Never fix, shorten with "...", or join two spans |
| `quote2_page`, `quote2` | optional second span (same rules), for an amount, award number or date printed elsewhere in the same document |
| `what` | one plain sentence in your words: who did or would do what, with whom, where. No adjectives of judgment |
| `actor` | `usaid` (USAID or its staff act), `usaid_funded` (a named party the document says USAID funds or supports acts), `usaid_with_usg` (USAID together with other US agencies) |
| `usaid_unit` | office, bureau, mission or body as printed (e.g. `DRG`, `OTI`, `USAID/Kenya`, `IRC`), else `` |
| `counterpart` | the organisation USAID funds, asks or works with here, as printed (e.g. `Internews`, `Meta`, `NSC`), else `` |
| `counterpart_type` | `implementer_or_grantee`, `platform_company`, `us_agency`, `foreign_government`, `multilateral_or_donor`, `research_or_university`, `media_outlet`, `other`, `` |
| `country` | countries or regions as printed, `;`-separated; `global` if said to be global; `United States` only if the document says the activity concerns the US; else `` |
| `activity` | exactly one of the activity codes below |
| `grade` | exactly one of the evidence grades below |
| `tests` | list of the test codes below that the **quoted words themselves** show (often empty: `[]`) |
| `tests_why` | for each code in `tests`, eight to thirty words on which quoted words show it; `` if `tests` is empty |
| `tests_unclear` | list of codes you considered and could not decide from the document, with a short reason in `note` |
| `attribution` | only when test `T3` is listed: `shown` (the audience is told USAID or the US government is behind it), `not_shown` (the document says or plans that it is not), `not_stated` |
| `amount_printed` | money exactly as printed for this activity (`$5 million`, `$464,368`), else `` |
| `award_printed` | award or contract number exactly as printed, else `` |
| `period_printed` | dates of the activity as printed, else `` |
| `doc_status` | `final`, `draft` (the document or its title says draft, or shows tracked comments), `unknown` |
| `confidence` | `high`, `medium`, `low`: how sure you are that the row states what the document shows |
| `note` | anything a checker must know (ambiguity, a second reading, OCR doubt); else `` |

### Activity codes (choose the closest; `other` needs a note)
`media_development` (support to outlets, journalists, investigative reporting) · `fact_checking` (support to fact-checkers or
verification) · `media_literacy` (public education on spotting false information) · `counter_messaging` (strategic
communications, "alternative narratives", campaigns meant to shift what an audience believes) · `paid_promotion` (ads, boosted
posts, influencers, creators, paid placement) · `platform_request` (a request or report to a platform company about specific
content, pages or accounts) · `platform_policy_engagement` (meetings, asks or channels with platform companies about their
rules, tools, data or partner programs) · `speech_monitoring` (social-media monitoring, listening, tracking of harmful speech,
lists of accounts, pages or outlets) · `research_analysis` (studies, surveys, reviews, primers, typologies) ·
`political_actor_support` (assistance to parties, candidates, opposition or pro-democracy movements, political participation
programs) · `election_support` (election administration, observation, election-period information work) ·
`civil_society_support` (grants and capacity for NGOs not covered above) · `law_or_regulation_support` (help to a foreign
government or regulator on laws or rules about online content or media) · `internal_coordination` (USAID's own councils,
guidance, staffing, budgets, taskings, training of its staff) · `interagency_coordination` (work with the NSC, State and its
Global Engagement Center, DoD, intelligence bodies, DHS/CISA and other US agencies) · `usaid_image_campaign` (communications
whose subject is USAID's or the US government's own reputation, visibility or branding) · `congress_or_us_public` (briefings to
Congress, US press handling, anything aimed at an audience in the United States) · `other`

### Evidence grades (grade what the document shows, not what you think happened)
- `A_funded`: the document states USAID pays or paid for it: an award number, an amount, "USAID-funded", "USAID-supported", "our
  grantee", "our program", a named implementing partner under a USAID activity.
- `B_done`: the document shows USAID staff doing it or reports it as done or under way, without showing money (an email that
  makes the request, a readout of a meeting held, a council that met, guidance that was issued).
- `C_proposed`: a plan, proposal, concept note, recommendation, funding request, draft, or talking points for a future ask.
  Nothing in the document shows it happened.
- `D_discussed`: the subject is raised, considered or asked about; USAID receives a briefing or an offer; no USAID action or
  plan is shown.

### The six tests (list a code only when the quoted words show it; when in doubt use `tests_unclear`)
- `T1` **platform content action**: USAID or a USAID-funded party asked, pressed or arranged for a platform company to remove,
  restrict, demote, label or demonetise content, pages or accounts, or set up or used a channel for such reports (trusted
  partner or escalation channels included).
- `T2` **monitoring speech**: USAID or a USAID-funded party monitored, tracked, catalogued or scored what people, pages, accounts
  or outlets say (social listening, harmful-speech tracking, lists or ratings of outlets or accounts).
- `T3` **paid or unattributed messaging**: USAID paid for, ran or planned messaging meant to shape what an audience believes: ads,
  boosted content, influencers or creators, "alternative narrative" or reputational campaigns. Fill `attribution`.
- `T4` **political actors abroad**: funding or assistance to parties, candidates, opposition or movements, or work aimed at a
  political outcome in another country.
- `T5` **USAID's own image**: money or staff effort spent on the reputation, visibility or branding of USAID or the US government
  rather than on an aid recipient.
- `T6` **US audiences**: the activity reaches or concerns audiences, speech, persons or public debate in the United States, or is
  coordinated with bodies whose subject is domestic US information (state it exactly as the document does).

## Every document gets a line in `docs.tsv`
Tab-separated, header `doc_id	pages_read	rows	nature	none_reason`. `nature`: at most twenty words on what the document is
(for example "email chain, USAID and Meta staff, a reported Facebook page in Guatemala"). `rows`: how many rows you wrote for
it. If zero, `none_reason` says why in a sentence (for example "calendar invitation with no content", "forwarded news
article; no USAID activity described"). A document with real USAID activity must not be left at zero.

## Honesty rules
- A quotation is the document's words or it is nothing. `given/check_rows.py` tests every quotation against the page text
  (after collapsing white space). A row that fails is fixed by re-copying from the page, never by changing the checker.
- Do not fill a field from memory or from general knowledge of USAID. Blank is correct when the document does not say.
- Do not upgrade: a draft proposal is `C_proposed` even if you believe it later happened. Do not downgrade either: if the
  document says USAID funds it, it is `A_funded`.
- Do not stretch a test. "Counter disinformation" by itself is not `T1` or `T2`; the words must show the act.
- If a page is unreadable or missing, say so in `docs.tsv` (`nature`) and in your report; never guess its content.

## Finishing
1. Run `python3 -I given/check_rows.py` in your folder until it prints `CHECK PASS`. It checks the shape of every row, every
   code, every quotation against its page, and that `docs.tsv` covers every document you were given with matching counts.
2. Write `REPORT.md`: documents read, rows written, rows per grade and per test, the five rows you are least sure of and why,
   pages you could not read, anything in this contract that was unclear or forced a bad choice. Its last line is exactly
   `report: complete` or `report: incomplete <reason>`.
3. Append to `ROUNDS.md` an entry of at most 30 lines: what this round set out to do, what changed, what failed and why, what a
   next round must check first. If `ROUNDS.md` already has entries, you were restarted: read it and your own `rows.jsonl` and
   `docs.tsv` first, keep what is there, and continue from the first document without a `docs.tsv` line.
Time limit: three hours. If you run short, finish the document you are on, run the checker, and end with
`report: incomplete <which documents remain>`.
