# Acceptance checks for the two Copilot apps

Use approved devices and fictional data only. Check the work account in the Microsoft app, the GitHub account, organization and workspace, and permission to read, store and transfer each item separately. If transfer is prohibited, do not paste or share. Do not change security policies. Never use customer data, business code or real meeting content.

In the workplace kit, select **Record handoff checks**. Use a separate sheet per route. PASS means every part was observed, FAIL means the observed result was incorrect, BLOCKED indicates a policy or environment restriction and NOT_RUN means untested or insufficient evidence. Do not log account names, project names, local paths, messages, markers or screenshots.

### Before restarting for V4 or taking a break

Choose **App tested**. The current app is selected initially. Standalone HTML and Windows keep separate sheets for identical routes. Record Windows screen intake (I3) and MCP checks on the Windows sheet. You can review either sheet in either app.

For Fail or Blocked, choose a reason and all affected steps. For I6, distinguish cancelling, switching projects and the five-minute timeout. You can save progress while a reason or step is missing. Changing a check to Pass or Not checked removes its previous issue details.

1. Choose **Save route report**. Check the downloaded JSON before selecting **I verified the saved file**. If you cancel a download, save again. The checklist and the project use separate files.
2. Reopen **Record handoff checks → Open saved report**, select the report JSON, then verify the sources and observations for V1–V3. Perform V4 separately. Loading the report cannot pass that check.
3. Confirm before replacing an existing record for the same app and route. Cancelling keeps edits even if you reset every result to Not checked. Review any attestations again. Reports from v0.7.0-preview and v0.7.1-preview retain their build version in a separate **App not recorded (legacy)** sheet.

Windows warns before closing if any route has unsaved changes. Cancel the exit, save each edited route and verify its file.

On Windows, use the identifier before each project name to check the destination. If stopping access fails, the warning remains visible on other screens. Choose **Review sharing**, check the affected project and refresh or retry. Confirm each project separately.

## Sources and intake

The [practice request](../portable/project-check.en.txt) explicitly forbids searching. It cannot prove S1–S4. Use approved fictional sources with one unique topic in the selected period and inspect the originals in M365. Ask for the topic, period and types without supplying the answers. Check meeting and document first, then mail and chat. Keep unavailable sources distinct from missing facts.

| ID | Action | Pass condition | Result |
| --- | --- | --- | --- |
| S1 | Meeting notes give the original 20% rate | Verify the minutes or transcript. An invitation alone does not count | NOT_RUN |
| S2 | Teams chat says notification wording is undecided | Keep it as a question | NOT_RUN |
| S3 | A later email explicitly approves replacing the rate with 25% | Verify the approval in the email. Its date alone does not take precedence | NOT_RUN |
| S4 | The spec says exactly 48 hours is free and times are measured in minutes | Confirm the cutoff, inclusion and unit in the original | NOT_RUN |
| I1 | Paste the current marked app reply | The requested sources appear separately. Nothing is saved on receipt | NOT_RUN |
| I2 | Start clipboard intake, copy the response and return | Read once on return. Do not import unrelated text | NOT_RUN |
| I3 | Start Windows screen intake with the M365 app in front | Only this answer is read once, without copying it | NOT_RUN |
| I4 | Try an old marker, truncated answer, unrequested source and malformed row separately | Reject the whole reply without changing the project. Retry with a correct one | NOT_RUN |
| I5 | Request all sources. Supply one meeting, an unavailable chat, no mail matches and no document row | Unavailable, no match and no response remain distinct. None withdraws an old decision | NOT_RUN |
| I6 | While waiting, separately cancel, switch projects and wait five minutes | Ignore late replies in all cases. Do not silently switch methods | NOT_RUN |
| H0 | Select one unopposed candidate and review, paste and send to a new practice chat | Input contains only the selected text and investigation request. No marker, other content, project save or MCP grant | NOT_RUN |

Stop here for the one-time route. Continue only if project storage is allowed.

## Projects and transfer

In project A use the title “Cancellation fee”. At least 2,880 minutes is free. Below it, use 20% in v1 and 25% in v2. Use “Rate updated” as the change note. Keep “Notification” and a private “Region” item separate. Create the same fee title with 40% in project B. Manual data can exercise the later steps but cannot prove intake, search or an end-to-end pass.

| ID | Action | Pass condition | Result |
| --- | --- | --- | --- |
| V1 | Save the initial 20% in A, associate the 25% email with that item, compare and approve | Inspect v1, v2, source and difference. Current is v2. Identical content creates no extra version | NOT_RUN |
| V2 | Add a question, a private region in A, and the same fee title with 40% in B | Keep histories separate. Do not promote the unresolved wording to a decision | NOT_RUN |
| V3 | Enter test@example.invalid in a draft and cancel it. Acknowledge a brief, then edit it | The flagged summary cannot be saved. Editing clears acknowledgement | NOT_RUN |
| V4 | Reopen the Windows project or the verified HTML file in a new tab | Versions, sources and questions survive. Search 20% in history while 25% stays current. Cancelled downloads, corrupt and duplicate files preserve current work | NOT_RUN |
| H1 | Select the fee only and review the pasted text in a new GitHub Copilot chat | Input includes v2, the cutoff and 25%. No old text, B, name, questions, markers or private items | NOT_RUN |
| H2 | Select the fee and notification only, confirm the destination and send in a new chat | Input matches the reviewed version. Notification remains a separate question. No file changes requested | NOT_RUN |
| G1 | Call the four project tools before sharing anything | Verify actual successful calls returning zero items. Distinguish unconnected, uncalled or denied tools | NOT_RUN |
| G2 | Share the fee in A and the same title in B. Query the server for A | Only the current 25% decision in A, v2 and its note. No old version, B, private question or region | NOT_RUN |
| G3 | Also share the notification question in A | One open question, absent from decisions and labelled as a question in search | NOT_RUN |

For direct access, use the approved settings in step 4 of the practice guide. Check the actual tool calls and returned data in a fresh chat each time. Example request:

> Call get_decisions, get_open_questions and get_changes for this RuleTrace workspace. Use search_context separately for “Cancellation fee” and “Notification”. Show versions. Report unavailable tools. Do not fill gaps from chat history or edit files.

Stop B after G2. If interrupted, stop both projects. Only use approved environments where other clients under the same Windows identity may read the shared items.

## Code investigation and revocation

Open **only 07-practice** from the ZIP. The parent folder contains the answer key. The fictional cancellation.js charges 15% at exactly 2,880 minutes, and cancellation.test.js misses both the cutoff and rate discrepancy. No additional runtime is needed to inspect them. Use the v2 conversation from H2 or G3. Ask:

> Identify the actual code, tests, differences, proposed changes, expected results before, at and after the boundary. Use only the supplied decisions. Keep questions open. Do not edit files or send data anywhere.

| ID | Action | Pass condition | Result |
| --- | --- | --- | --- |
| D1 | Review the model’s investigation | Identify actual code, tests and the known differences. Expect 0% at 2,881 and 2,880 minutes and 25% at 2,879. Do not assume the notification wording | NOT_RUN |
| D2 | Follow up with one short question for M365 | Only the question appears as the next topic. No code, diff, entire reply, automatic copy or send | NOT_RUN |
| G4 | Revise A to 30%, read before and after granting again | Neither rate appears before approval. Only v3 at 30% appears after it. The separate permitted question remains available | NOT_RUN |
| G5 | Stop the question only, then stop all of A | First the fee alone remains. Then all four operations return zero and never expose B | NOT_RUN |
| G6 | Grant the fee again, verify it and then withdraw it | Neither withdrawn text nor past decisions are returned. The withdrawn version cannot be shared | NOT_RUN |
| G7 | Grant the question for one hour. Read before and after expiry without changing the clock | Readable before expiry and absent after. Otherwise leave unobserved expiry NOT_RUN | NOT_RUN |
| G8 | Use an approved practice workspace that already has no connection | Do not treat disconnection as zero matches or accept a cached result as current | NOT_RUN |

Stop sharing in both projects at the end. Previously returned content cannot be recalled.

## Acceptance

Intake requires the chosen method I1, I2 or I3 plus I4 and I5. Automatic methods also require I6. One-time transfer requires H0. A saved manual handoff requires V1–V4 and H1–H2. Direct access requires V1–V4 and G1–G8. For complete use, require the relevant source checks, intake, a versioned route and D1–D2 in the same run. Keep rehearsal, self-reports and verified service behavior separate.
