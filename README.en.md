# RuleTrace

[日本語](README.md) · [Try it at work](portable/company-check.en.txt) · [Python and CI (Japanese)](docs/python.md)

**Turn decisions from meetings, chats, emails and documents into a code review request for GitHub Copilot.**

The meeting says 48 hours. An email still says 24. Which cancellation cutoff should GitHub Copilot use?

RuleTrace **organizes the Microsoft 365 Copilot app’s reply by source**. Select the decisions you can share to prepare a request for GitHub Copilot to check the code, identify gaps and propose fixes and tests. This also works for UI and API changes.

**[Download standalone HTML](https://github.com/awano27/RuleTrace/releases/download/v0.5.0-preview/RuleTrace.html)** · [Windows x64 ZIP](https://github.com/awano27/RuleTrace/releases/download/v0.5.0-preview/RuleTrace-Windows-x64-v0.5.0-preview.zip) · [Workplace check](https://github.com/awano27/RuleTrace/releases/download/v0.5.0-preview/RuleTrace-Company-Check-v0.5.0-preview.zip)

Open `RuleTrace.html` in Edge or Chrome and select **EN → M365 replies → Run rehearsal**. Try it without accounts or real meetings. These downloads are from [v0.5.0-preview](https://github.com/awano27/RuleTrace/releases/tag/v0.5.0-preview).

<picture>
  <source media="(max-width: 600px)" srcset="docs/m365-mobile.en.png">
  <img src="docs/m365.en.png" alt="A fictional booking. Only the meeting’s 48-hour cutoff and 25% fee are selected. The chat is open, the 24-hour email proposal was withdrawn and the document is unavailable.">
</picture>

## From the M365 Copilot app to GitHub Copilot

1. **Choose what to look up.** In **M365 replies**, enter a topic such as “Refunds for store pickup”. Select 7, 30 or 90 days and the relevant meetings, chats, emails and documents.
2. **Ask M365 Copilot.** Select **Copy and wait for reply**. Paste the request into the app with your work account. Review the scope and send it yourself.
3. **Review the reply.** Use one of the methods below. Check the underlying sources in the app. Open questions, withdrawn proposals, unavailable or missing sources and detected conflicts cannot be selected for the brief.
4. **Prepare a brief.** Select the summaries you can share and choose **Review brief**. Edit the text, confirm it is safe to share and copy it. Open the relevant project in GitHub Copilot Desktop App and paste and send the request yourself.

| Version or mode | How to get the M365 Copilot reply |
| --- | --- |
| [Windows x64](https://github.com/awano27/RuleTrace/releases/download/v0.5.0-preview/RuleTrace-Windows-x64-v0.5.0-preview.zip) | This preview is unsigned. If your organization permits it, extract the ZIP and open `RuleTrace.exe`. Choose **Read the app reply automatically**. Keep the supported Windows app in front until the reply finishes. If the app exposes its text, you can skip copying the reply. [Startup guide](portable/windows/START.txt) |
| [Standalone HTML](https://github.com/awano27/RuleTrace/releases/download/v0.5.0-preview/RuleTrace.html) | Copy the entire reply block and return. RuleTrace reads clipboard text once and accepts only a matching, correctly formatted reply. |
| Manual receipt | Choose **Manual receipt** and paste the reply including both markers. |

Automatic receipt waits for **one reply for up to five minutes**. You can cancel. If reading is blocked, use only methods allowed by your organization. Markers help match a reply to a request. They cannot authenticate the sender or validate a decision.

M365 Copilot searches your sources. Access depends on [licensing and the sources you provide](https://support.microsoft.com/en-au/microsoft-365-copilot/catch-up-on-work-quickly-using-microsoft-365-copilot-chat). RuleTrace does not sign in to your account or require Work IQ setup. The Windows preview has been tested against synthetic Windows controls. Use the [fictional workplace check](portable/company-check.en.txt) to verify your app and organization’s setup.

## Ordered at A, collected at B. Which payment gets the refund?

Suppose you’re reviewing a refund for an order collected at another store. Here’s a fictional example.

| Source | What matters for this review |
| --- | --- |
| Meeting notes | Refund the payment at the store that took the order. |
| Teams chat | Customers can order at A and collect at B. |
| Outlook email | The team withdrew the pickup-store proposal and approved the ordering store. |
| Specification | Each store issues its own order numbers. A match needs both the store and the order number. |

<details>
<summary><strong>Optional prompt to review several sources manually with Microsoft 365 Copilot</strong></summary>

Specify the meeting, Teams chat, Outlook email or documents you’re allowed to use and replace [feature]. For a single meeting, you can also use **Import from M365 → Copy prompt** in RuleTrace.

```text
Use the specified meetings, chats, emails and documents to prepare
two sections for [feature].

Developer brief
Scope — the feature name
Confirmed rule — one per line, including numbers, units, whether
a cutoff is inclusive and any exceptions
Example — a synthetic input or action → expected result
Open questions — unresolved points and conflicts between sources

References for my review
Give the source type and date for each rule. List withdrawn proposals
and any sources you could not access separately.

For payment matching, use the form
"Match payments by [store type] and [number type]."
Do not guess. Omit names, customer details, internal IDs, URLs and quotes.
```

Keep the references for your own review. Check the original wording. If an exception is missing or the sources still disagree, ask the decision owner before proceeding.

</details>

**Already confirmed the rule with Work IQ or another source?** Paste a single line like this into **Import from M365**.

```text
Match payments by ordering store and order number.
```

## Ask GitHub Copilot and check the reply

For **order and payment matching** and **cancellation cutoffs and fees**, you can also include synthetic data and expected results. If the imported candidate offers **Review rule**, start at step 2 below.

<details>
<summary><strong>Copy a request directly into GitHub Copilot for tasks without SQL</strong></summary>

Replace the first four fields with the developer brief from the previous step. Review what you can share and paste the brief and request together into GitHub Copilot.

```text
Scope — [feature or file]
Confirmed rule — [what should happen and when]
Example — [input or action] → [expected result]
Open questions — [what still needs a decision, or none]

Inspect the relevant code and tests. Explain any difference between
the current behavior and the rule. Suggest a fix and a regression test
if needed. Ask about open questions. Do not edit files.
```

</details>

1. **Paste the rule.** Select **Import from M365**, paste the line into **Decisions or meeting summary** and choose **Find decisions**. Use the same field for rules from chats, emails and documents.
2. **Confirm the behavior.** Select the candidate and choose **Review rule**. Choose the ordering store and set **Pickup at another store** to **Allowed**. Select **Compare with rule**. This restores the sample SQL, so save any previous query you need first.
3. **Ask about your project.** Select **Ask GitHub Copilot**, check the prompt and choose **Copy prompt**. Open the relevant project in GitHub Copilot Desktop App and paste the prompt into chat. Add the file or function to inspect if you know it.
4. **Verify the reply.** Back in RuleTrace, choose **Paste reply**, enter the single read-only SQLite `SELECT` from the response and select **Run this SQL**.

**Reuse the same context.** Open **Ask GitHub Copilot** again. If the pasted query differs from the expected results, the prompt asks for a fix. If it matches, the prompt asks for regression tests and one more case to check.

<details>
<summary><strong>What goes into the prompt?</strong></summary>

This example includes table definitions, seven synthetic cases, expected rows and comparison counts. The prompt starts with the following request.

> Inspect the relevant code and reproduce its current behavior using the synthetic tables below. Ask which code to inspect if unclear.
>
> Rule · Match payments by the ordering store and order number.

The standard prompt omits the original messages and pasted SQL. It includes the values in your chosen rule. Check that you can share them before copying.

</details>

## Would you merge this change?

**Two orders, ¥8,000. Which payment gets the refund?** Stores A and B each have an order numbered `00123` for ¥4,000. A customer returns order O1, **placed at A and collected at B**. Which payment would the query select?

<picture>
  <source media="(max-width: 600px)" srcset="docs/review-mobile.en.png">
  <img src="docs/review.en.png" alt="Both orders cost ¥4,000. Dashed lines connect O1 to P1 and O2 to P2. The query crosses the lines and swaps the payments.">
</picture>

The policy calls for the payment at the store that took the order, **P1** at A. The sample query matches on the pickup store. It selects **P2** at B, the payment for another order. The count and total still match.

Open [RuleTrace.html](https://github.com/awano27/RuleTrace/releases/download/v0.5.0-preview/RuleTrace.html) in a fresh tab to try this example without Copilot. Select **Try the fix** to match by ordering store. The lines uncross, and the results go from **6 of 7 cases differing to all 7 matching**. Choose **Show original** to compare again. The example never issues a refund.

Using the published v0.4.0 release? Choose **Paste SQL → Use suggestion → Run this SQL** to try the same fix.

<details>
<summary><strong>See the one-line fix and the results</strong></summary>

```diff
-  ON p.pay_store = o.pickup_store
+  ON p.pay_store = o.order_store
```

| What you check | Before | After |
| --- | --- | --- |
| Base case count and total | 2 orders · ¥8,000 | 2 orders · ¥8,000 |
| Refund for O1 | P2 at B | **P1 at A** |
| Refund for O2 | P1 at A | **P2 at B** |
| Base case and six more cases | 6 of 7 differed | **All 7 matched** |

[Result after the fix](docs/review-fixed.en.png) · [Original SQL](ruletrace/samples/orders.sql) · [Revised SQL](examples/fixed.sql)

</details>

## Review your own change

Choose **Help** in the sidebar to jump to a task. On a narrow screen, open the menu in the upper left.

- **Decide whether to merge a suggestion.** Select **Review rule** and choose how to match payments. Open **Paste SQL**, enter one SQLite `SELECT` using the example tables and columns, then choose **Run this SQL**. Select **See more cases** to check different order numbers and amounts.
- **Clarify an ambiguous rule.** Select **Export question** to share a concrete example with the person who owns the decision. Should a purchase made at A and collected at B use A’s payment or B’s? Leave the rule on hold until you know.
- **Catch the same bug next time.** Use **Save test** to export the rule as JSON. Reopen it under **Saved tests → Import JSON** and run the new query against it. If you omit an edited query from the export, paste it again when you need it.

### What happens exactly at the free shipping threshold?

Shipping is free on orders of ¥5,000 or more. Who still gets charged?

1. Open **Custom rules** and select **Run tests**.
2. Orders of ¥4,999 and ¥5,001 pass. [Only the ¥5,000 order incurs a ¥500 fee instead of zero.](docs/custom-rule.en.png)
3. Select **Generate from rule** to change `> 5000` to `>= 5000`. Run the tests again. All three cases match.

For an exception such as free shipping for members, choose **Tables & expected rows** and try the [member and guest cases](examples/member.json). To use project identifiers, open **SQL editor → Map to project tables**.

## First use at work

**Find decisions** recognizes specific wording in Japanese and English. For example, `Cancellations are free at least 48 hours before the booking, otherwise 25%.` includes exactly 48 hours in the free period. Use **Custom rules** for other policies such as shipping.

Use the [workplace kit](portable/company-check.en.txt) with fictional data only. The [local rehearsal](docs/workplace.en.png) tests a faulty and a corrected query at 2,881, 2,880 and 2,879 minutes. Exactly 2,880 minutes must be free. The faulty query charges 25%.

Only try the two app steps in an approved environment. The report stores the check results and your own confirmation. It excludes SQL, pasted replies, names and device details. RuleTrace cannot verify the identity of either service. If your organization restricts local HTML, use the [text guide](RuleTrace-Copilot.en.txt) for manual review. SQL execution remains unverified in that case.

## All seven cases pass. Why is the ¥1,739 payment missing?

On the order example, select **Paste SQL**, enter this query and choose **Run this SQL**.

```sql
SELECT o.order_id, p.payment_id, p.amount
FROM orders o
JOIN payments p ON p.pay_store = o.order_store AND p.ref_no = o.order_no
WHERE p.amount <> 1739;
```

The original seven examples still pass. RuleTrace adds 1,738, 1,739 and 1,740. The payment at 1,739 disappears. Choose **Retain failures** to preserve that input even after the number disappears from the query.

RuleTrace checks up to four distinct boundaries, testing nearby integers. The scanner handles direct and reversed comparisons, `BETWEEN`, `IN`, their negations, simple `CASE` expressions and fixed integer offsets. Functions, decimals and more complex expressions may need manual inputs.

## Test your own tables

- **Threshold** generates the values immediately below, at and above an integer threshold. Add further integers under **Table, columns and extra values**.
- **Tables & expected rows** accepts typed tables and explicit cases. In **Edit examples**, enter strings such as `"A1"`, numbers such as `100` or `null`. Column names and order must match. Row order is ignored and duplicate counts are checked.
- **Import table definitions** reads names and types from simple `CREATE TABLE` statements. It never runs DDL. Constraints, defaults and indexes are outside this model. The starting example reads the first table. Set your expected rows and query before interpreting it as a business check.

The custom editor supports up to four tables with 12 columns each, 20 input rows per table per case, 80 expected rows per case, and 24 explicit cases. Use TEXT, INTEGER or REAL and simple ASCII identifiers. [Example query](examples/member.sql) · [Limits and implementation notes in Japanese](portable/README.md)

## What stays on your device

Clearing or leaving **M365 replies** discards the reply. **A summary-based brief includes the selected text.** Remove private details and embedded instructions. External chats, clipboard history and downloaded files are outside RuleTrace’s control.

Portable inputs and history live in the current tab. Export a JSON test to reuse it. Including SQL is optional. Custom test files include the schema, rules, synthetic rows and expected output. Keep real records out of them.

Standard review prompts omit the original source text and pasted SQL. SQL-derived boundary values are optional. Custom prompts omit identifiers and test data until you select the sharing option. Review the preview before copying it to another service.

**A match applies to the examples checked in SQLite.** Check the source interpretation, the fidelity of any Copilot-generated query and production database behavior separately.

## Downloads and developer tools

**M365 replies** is available in `v0.5.0-preview`. [Portable ZIP with guides](https://github.com/awano27/RuleTrace/releases/download/v0.5.0-preview/RuleTrace-Portable-v0.5.0-preview.zip) · [Release notes and files](https://github.com/awano27/RuleTrace/releases/tag/v0.5.0-preview) · [SHA-256 checksums](https://github.com/awano27/RuleTrace/releases/download/v0.5.0-preview/SHA256SUMS.txt). Select **EN** after opening the app. The stable v0.4.0 release predates **M365 replies**.

The published v0.4.0 release is available as [standalone HTML](https://github.com/awano27/RuleTrace/releases/download/v0.4.0/RuleTrace.html), a [portable ZIP with guides](https://github.com/awano27/RuleTrace/releases/download/v0.4.0/RuleTrace-Portable-v0.4.0.zip) or a [workplace check ZIP](https://github.com/awano27/RuleTrace/releases/download/v0.4.0/RuleTrace-Company-Check-v0.4.0.zip).

Run exported custom tests or the bundled samples with Python 3.11 or later. The `--sql` argument explicitly chooses the query to run. The command reports counts and failing case numbers. Exit codes are 0 for a match, 1 for differences and 3 for invalid or unsupported input.

```sh
python -m ruletrace custom examples/shipping.json --sql examples/shipping.sql
python -m ruletrace custom examples/member.json --sql examples/member.sql
```

To run the local Python UI, use `python -m ruletrace serve`. Select **EN** after opening the page. The Python workflow also supports reviewed regression files, CSV checks and optional MCP tools.

```sh
python -m pip install ".[test]"
python -m playwright install chromium
python -B portable/build.py
python -B -m unittest discover -s tests
python -B tests/browser.py
python -B tests/portable.py --browser chromium
python -B tests/extended.py --browser chromium
python -B tests/receipt.py --browser chromium
python -B tests/stdio.py
```

[Python guide in Japanese](docs/python.md) · [GitHub Actions](.github/workflows/test.yml) · [Releases](https://github.com/awano27/RuleTrace/releases) · [MIT license](LICENSE)
