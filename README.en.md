# RuleTrace

[日本語](README.md) · [Quick start](RuleTrace-Copilot.en.txt) · [Workplace instructions](portable/company-check.en.txt)

**Check whether a SQL query does what the meeting agreed.** Define the expected outcome, run the query against synthetic data, and keep the examples that exposed a mistake.

**[Download RuleTrace.html](https://github.com/awano27/RuleTrace/releases/download/v0.4.0/RuleTrace.html)** · [Portable ZIP with guides](https://github.com/awano27/RuleTrace/releases/download/v0.4.0/RuleTrace-Portable-v0.4.0.zip) · [Workplace check ZIP](https://github.com/awano27/RuleTrace/releases/download/v0.4.0/RuleTrace-Company-Check-v0.4.0.zip)

Save the HTML file, open it in Edge or Chrome, and choose **EN** in the top right. The examples run offline, without an account, Python, a database connection or a server.

## Find a shipping error in three steps

The agreed rule is free shipping on orders of 5,000 or more. Below 5,000 the fee is 500.

1. Select **Custom rules** in the sidebar, then **Run tests**.
2. Only **5,000** fails. The expected fee is 0. The query charges 500. Select the card to inspect the input and both results.
3. Select **Generate from rule** and **Run tests** again. The query now compares `>= 5000`. All three cases match.

![Shipping fees at 4,999 and 5,001 match. At 5,000 the query returns 500 instead of 0.](docs/custom-rule.en.png)

Change the threshold, comparison or fees to try your own rule. The query stays editable, so you can test the same code against a revised decision.

## Choose a workflow

| Goal | Where to start | What happens |
| --- | --- | --- |
| Try a meeting decision | Import from M365 | Review proposed rules for store matching or cancellation fees. |
| Use project identifiers | SQL editor → Map to project tables | Map the current rule to your own table and column names. Generate a fresh sample query and synthetic rows. |
| Model customer tiers and exceptions | Custom rules → Tables & expected rows | Edit inputs and expected results across multiple tables. Try the [member shipping example](examples/member.json). |
| Preserve a failing input | Retain failures → Save JSON | Reopen the file under Saved tests and rerun it after a fix. |
| Check your setup at work | Workplace check | Rehearse locally and separately record your own checks with both Copilots. |

## Move from a meeting to a tested query

Work IQ or Microsoft 365 Copilot can be the source of the agreed decision. RuleTrace creates expected results and checks SQL in a local SQLite engine. You control the copy and paste steps.

1. **Get the decision.** Choose **Import from M365**, review the prompt and copy it into M365 Copilot. Paste the reply into RuleTrace. You can also start with this sentence.

   `Cancellations are free at least 48 hours before the booking, otherwise 25%.`

2. **Check the wording.** Choose **Find decisions**, compare each candidate with the source, then choose **Review rule** and **Compare with rule**. Confirm what happens exactly at the deadline. Applying a new meeting clears the previous query and restores sample SQL.
3. **Ask about current behavior.** Choose **Ask GitHub Copilot** and review the prompt. Paste it into GitHub Copilot Desktop App with the relevant project open.
4. **Verify the reply.** Choose **Paste reply**, enter a single SQLite SELECT or a reply with one SQL code block, then **Run this SQL**. Use the failing inputs to review a proposed correction and rerun the same cases.

The parser recognizes specific Japanese and English wording for two families of rules. Rejections, exceptions and unresolved items can require review. Check the original decision before relying on a candidate. For other policies, use **Custom rules**.

### First use at work

Use the [workplace kit](portable/company-check.en.txt) with fictional data only. The [local rehearsal](docs/workplace.en.png) tests a faulty and a corrected query at 2,881, 2,880 and 2,879 minutes. Exactly 2,880 minutes must be free. The faulty query charges 25%.

Only try the two app steps in an approved environment. The report stores the check results and your own confirmation. It excludes SQL, pasted replies, names and device details. RuleTrace cannot verify the identity of either service. If your organization restricts local HTML, use the [text guide](RuleTrace-Copilot.en.txt) for manual review. SQL execution remains unverified in that case.

## When a matching total hides a wrong payment

The [opening example](docs/board.en.png) has two orders and two payments totaling ¥8,000. Store A takes order O1 and store B handles pickup. The query matches by pickup store and swaps the payments. The count and total still agree.

Choose **Paste SQL** → **Use suggestion** → **Run this SQL**. All seven cases now match. Try this query next.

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

Portable inputs and history live in the current tab. Export a JSON test to reuse it. Including SQL is optional. Custom test files include the schema, rules, synthetic rows and expected output. Keep real records out of them.

Standard review prompts omit the meeting text and pasted SQL. SQL-derived boundary values are optional. Custom prompts omit identifiers and test data until you select the sharing option. Review the preview before copying it to another service.

**A match applies to the examples checked in SQLite.** Review the meeting interpretation, the fidelity of any Copilot-generated query and production database behavior separately.

## For developers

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
python -B tests/stdio.py
```

[Python guide in Japanese](docs/python.md) · [GitHub Actions](.github/workflows/test.yml) · [Releases](https://github.com/awano27/RuleTrace/releases) · [MIT license](LICENSE)
