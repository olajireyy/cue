# Current owner files

Start here. Reviewed 11 October 2026.

- Current Word reports: [CSC392 Cue software project](reports/CSC392_Cue_Software_Project_Report.docx), [CSC394 database project](reports/CSC394_Cue_Database_Project_Report.docx), [CSC396 Office practical](reports/CSC396_Office_Practical_Report_With_Screenshots.docx), and [CSC398 SIWES](reports/CSC398_SIWES_Report_With_Screenshots.docx).
- [Current private maintenance manual](documentation/Cue_Private_Maintenance_Manual.docx) — owner operations and the step-by-step native release checklist, reviewed 11 October.
- [Project defense guide](documentation/Cue_Project_Defense_Guide.docx) — architecture, likely questions, demo route and screenshot replacement map.
- [Current notification setup guide](documentation/Cue_Notification_Setup_Guide.docx) — reviewed 11 October; includes WhatsApp message edit adaptation and current versioned downloads.
- [Evidence still needed](evidence/EVIDENCE_CHECKLIST.md) and [changes since the reports](evidence/CHANGE_NOTES.md).
The local-only `FILE_REGISTER.json` records SHA-256 hashes and sizes; it is not proof of test success and is not included in the GitHub backup.

Cue has a public `/download` page and update notices for installed Android and Windows apps. The current source defaults advertise Android code 19 and Windows 0.2.5 from public GitLab commit `ca0761889906c35ecec69f1008a1e6aa50e658d4`. The owner reports that both downloads and apps work. Both pinned download URLs returned HTTP 200; the uploaded bytes were not independently hash-compared in this update. The local reference builds are `../qa/native-builds/Cue-Android-f771a3a-v19.apk` (SHA-256 `BD2C1940519551BACA1616EF8F0435923ACA259C3D3694327304AB40941764A6`) and `../qa/native-builds/CueSetup-ecb80c3-v0.2.5.exe` (SHA-256 `D78E6A70CD611EC274BF98FA923950A184F8703CD988988840BC58763E4DB826`). Windows notification and reminder tray previews sounded for about ten seconds with the saved setting; detailed due-reminder and new-item cases remain in the evidence checklist. Minimum supported versions remain off.

Future workflow downloads use version-only filenames: `Cue-Android-v<versionCode>.apk` and `CueSetup-v<major.minor.patch>.exe`. The current GitLab files keep their older commit-bearing filenames. Keep the source commit, workflow run, signer/version, size and SHA-256 in release records, and pin each download URL to a GitLab commit. The step-by-step release procedure is in README_HANDOVER.md and the maintenance manual.

The reports directory contains the four individual Word reports and [the 11 October package](reports/Corrected_Course_Reports_Updated_2026-10-11.zip). The ZIP includes those reports and blank evidence files; previous packages are in dated local history. The documentation directory includes editable Markdown sources for all three guides. Keep the original blank CSV evidence register and use a copy when recording results.

Earlier Android and Windows builds remain in local QA/history for rollback and provenance; they are not the current release. Their build IDs, hashes and test limits are recorded in [change notes](evidence/CHANGE_NOTES.md). Do not treat old status paragraphs in historical snapshots as current.
The full earlier development-history manual is preserved at ../history/2026-10-06/private-docs/deliverables/Cue_Private_Development_and_Maintenance_Manual.docx. It contains historical reasoning, examples and defence material; the current manual supplies operational corrections and points back to that history. Other dated copies in `../history/` are rollback snapshots. Open them only when tracing an earlier claim or recovering a previous version; they are not additional current deliverables.

The linked Word reports and guides, this index, the blank evidence template and the two evidence notes are backed up in the private Cue GitHub repository. The current dated report ZIP, editable Markdown guide sources, completed evidence, screenshots, QA and dated history remain local; only the loose allowlisted Word files and indexes are backed up in private GitHub. See ../README.md for archive locations and maintenance rules.
