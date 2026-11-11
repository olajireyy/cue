# Current Cue documents

Reviewed 11 November 2026 against source commit 5bc78ad. The README is the main source/setup document; the relevant reports are the academic deliverables. A separate repository or extra supervisor manual is optional.

## Reports

- [CSC398 SIWES report](reports/CSC398_Student_Industrial_Work_Experience_Scheme_Jibril_Olajuwon_Olajire.docx): March-August placement, with an assessment/access note separating later project work.
- [CSC394 database report](reports/CSC394_Cue_Relational_Database_Design_and_Implementation_Jibril_Olajuwon_Olajire.docx): database lifecycle from message detection through review, confirmation, reminders and delivery evidence. Appendix C documents the six-step SQL Server exercise with supplied screenshots; run the accompanying [SQL Server T-SQL exercise](reports/CSC394_Appendix_C_SQL_Exercise.sql) to produce its query and result grids.
- [CSC392 software report](reports/CSC392_Cue_Message_Based_Event_Detection_and_Reminder_Management_Jibril_Olajuwon_Olajire.docx): updated 11 November with the implemented technology stack and Windows companion architecture, a fuller 5.5 verified-results section, and a complete numbered figure list. Appendix B and C interface material is integrated into Chapter 4.
- [CSC396 Office practical report](reports/CSC396_Practical_Application_of_Data_and_Information_Presentation_Skills_Jibril_Olajuwon_Olajire.docx): practical material, a corrected 14-slide defense outline and the owner-supplied title-slide snapshot.

The owner confirmed the results verified on 24 October. Record this as owner-reported acceptance and attach supporting captures/test records. Required supervisor signatures remain genuine sign-off fields. Do not relabel October development as March-August placement work.

## Setup and owner references

Use the root [README](../../README.md) for a fresh local SQLite setup without production accounts. The [handover README](../../README_HANDOVER.md) covers operational detail. The CSC392 report now documents the implemented web, database, WhatsApp worker and Windows companion technologies, and records the completed operational acceptance checks and verified phone alert result.

The private [maintenance manual](documentation/Cue_Private_Maintenance_Manual.docx) and [notification guide](documentation/Cue_Notification_Setup_Guide.docx) were reviewed on 24 October. The [defense guide](documentation/Cue_Project_Defense_Guide.docx) was revised on 10 November against the current detection and reminder workflow. They are owner references, not documents to share blindly with every assessor. Their editable Markdown sources stay local.

## Evidence and document package

See [screenshot upload checklist](evidence/EVIDENCE_CHECKLIST.md#screenshots-and-evidence-to-upload), [evidence checklist](evidence/EVIDENCE_CHECKLIST.md), [change notes](evidence/CHANGE_NOTES.md) and the blank CSV register. Keep a separate completed register with permitted evidence. FILE_REGISTER.json verifies file hashes, not academic acceptance.

The current package is [Cue reports updated 11 November](reports/Cue_Reports_Updated_2026-11-11.zip). It includes the four reports, the CSC394 Appendix C SQL exercise and a short context README; it contains no source tree, private owner guides, credentials or production data. It is not a completed source-and-evidence submission. The previous current reports and package inputs are preserved in `history/2026-11-10-defense-revision-before/` with `MANIFEST.json`. Earlier packages are also preserved in dated history. The final flash-drive copy must be curated separately and checked against the assessor's required format.

The existing private Git backup remains limited to the explicit current-document allowlist. New local checklist files, report ZIPs, guide sources, current hashes, completed evidence and history are not automatically backed up to GitHub.


## Screenshots received on 26 October 2026

Six original captures are retained in the local private evidence folder with hashes and a dated upload register. S02 now has an Android event-time alarm and an advance-alert capture; Figure 4.8 is replaced and the advance alert appears in Appendix C. Device/OS/app version and actual capture date remain unspecified. The displayed Android event date is Friday 23 October, not evidence of a 26 October test. S03 has an empty scan form, a pending Class Inbox entry and a Scheduled Class entry; the input message and the action sequence are not shown. The sixth image shows connected-account statuses and a personal Gmail address; it is retained locally but omitted from the submission report. S01 still needs the Windows alarm popup. Rules/Settings, four account-email receipts, schema/backup evidence and required signatures remain outstanding uploads. Still images do not establish audible duration, offline ringing or cross-device control outcomes. No new device test was executed during document preparation.


## Additional Windows evidence received on 26 October 2026

Four more originals are retained under screenshots/2026-10-26-tray with hashes. Figure 4.7 now uses the Windows Project review local test alarm; Appendix D documents tray commands, test callbacks, real queued actions, and the advance-alert sample. This closes the missing Windows interface image, not scheduled-delivery/action verification. The two older images containing phone numbers stay local; the 8 October image explicitly says via Microsoft Edge and is classified as browser push. Prior dated checklist entries are superseded only as to the missing Windows image. Still useful: tray-menu screenshot, build identification and an action/outcome log for tests and a real scheduled alarm. No new installed-device test was run by the document editor.


## Clean assessment package prepared 27 October 2026

A separate local folder, Cue_Submission_2026-10-27 on the Desktop, contains curated source, the four current reports and additional detection-rules/table-list screenshots. Its START_HERE.md gives independent SQLite setup through assessment.py, which clears inherited production configuration. The export omits Git history, production CI workflows, private owner guides, credentials, databases, sessions and installed dependencies. Native sources remain available for review but require an assessor-owned backend and rebuild for independent use; production download links are not the independent demonstration.

The reports are unchanged from their last reviewed versions. Genuine signatures will be supplied later by the responsible signatories. New screenshots are supplied separately with captions: they show a rules screen and hosted table list, not saved-rule persistence or a successful restore. Existing historical measurements and placement dates are unchanged. See the package VERIFICATION.md for checks performed on this export; screenshot evidence is not a new installed-device test. This private academic package retains report author/placement context and is not a public anonymized release. A separate repository is unnecessary for a flash-drive hand-in.



## Phone alert test clarification on 11 November 2026

The owner confirmed that Cue was tested on a phone and that the alert was received and sounded. The CSC392 and CSC394 reports and defense materials now record this successful observed result. The test device, operating system, app version and exact test date were not supplied in the current record, so the result is limited to the tested setup; it does not imply that every platform or condition was tested. The older October screenshot notes concern what the still images themselves prove and remain unchanged.
