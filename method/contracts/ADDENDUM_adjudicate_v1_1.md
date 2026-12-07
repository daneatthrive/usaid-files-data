# Addendum to the adjudicating contract: release adjudicate-v1.1 (2026-12-07)

The first adjudicating lane (x3_01, under adjudicate-v1) reported these points as unclear. The rulings follow what that lane
did, so its decisions and yours are comparable. Where a ruling differs from the contract, the ruling wins.

1. A finding that says a field is wrong without giving the corrected value (for example `what_ok` = `no` with an empty
   correction): if the finding is right, decide `amend` and write the corrected value yourself in `final`.
2. An added row that is only the total of items the same document's rows already record one by one ("launched four
   campaigns", where each campaign has its own row): `reject` as a repeat, naming those rows in `reason`.
3. A product of a named organisation that carries USAID's branding together with the standard line that its views "do not
   necessarily reflect the views of USAID" (or that it was "made possible by the support of the American people through
   USAID") shows a USAID-funded product: `A_funded`, actor `usaid_funded`, when the page shows that organisation producing it.
4. You may correct a field the finding did not raise when the page plainly shows it wrong (decision `amend`); say in `reason`
   which correction is yours and not the auditor's.
