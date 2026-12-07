# Addendum to the reading contract: release extract-v1.1 (2026-12-07)

The first lane (x1_01, read under extract-v1) reported the points below as unclear. These rulings settle them the way that
lane resolved them, so its rows and yours are comparable. Where a ruling differs from the contract, the ruling wins.

1. A purchase by USAID itself is `A_funded` even when no amount is printed: an ad buy, boosted posts, paid placements, a
   contract with a vendor.
2. A test may rest on `quote` or on `quote2`. If the words that show a test stand in a neighbouring sentence, extend `quote`
   to include them (up to 600 characters) or put that sentence in `quote2`. Do not list a test whose showing words are in
   neither; use `tests_unclear` and say where the words are.
3. Where a page is given twice (text layer and OCR), quote either; prefer the text layer when both carry the words.
4. If the best span is under 40 characters (a list item), extend it to the neighbouring words and say so in `note`.
5. `doc_status` is `draft` also for a document marked pre-decisional or "for discussion", or one carrying comment bubbles or
   tracked edits.
6. Topics listed in an outline, an agenda or a table of contents are not activities. A list of things USAID did, funds or
   will do is one row per item.
7. An aggregate ("more than 70 programs") is one row with the aggregate as printed; never invent its members.
8. In another agency's document (a State cable, an NSC paper) write rows only for what it says USAID does.
9. Do not create a file named `DONE`; the supervisor does. A helper script of your own may live in `tools/`; never change
   anything in `given/`.
