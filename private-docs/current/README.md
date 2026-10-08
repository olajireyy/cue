# Current owner files

Start here. Reviewed 8 October 2026.

- Current Word reports: [CSC392 Cue software project](reports/CSC392_Cue_Software_Project_Report.docx), [CSC394 database project](reports/CSC394_Cue_Database_Project_Report.docx), [CSC396 Office practical](reports/CSC396_Office_Practical_Report_With_Screenshots.docx), and [CSC398 SIWES](reports/CSC398_SIWES_Report_With_Screenshots.docx).
- [Current private maintenance manual](documentation/Cue_Private_Maintenance_Manual.docx) — owner operations, reviewed 8 October.
- [Project defense guide](documentation/Cue_Project_Defense_Guide.docx) — architecture, likely questions, demo route and screenshot replacement map.
- [Current notification setup guide](documentation/Cue_Notification_Setup_Guide.docx) — reviewed 8 October; includes the Android APK signing transition.
- [Evidence still needed](evidence/EVIDENCE_CHECKLIST.md) and [changes since the reports](evidence/CHANGE_NOTES.md).
The local-only `FILE_REGISTER.json` records SHA-256 hashes and sizes; it is not proof of test success and is not included in the GitHub backup.

The current application source has a public `/download` page and native update-notice logic. The public links still point to the older verified Android APK from `001e285` (build code 13) and Windows installer from `3a53a9e` (version 0.1.0). Local QA copies are `../qa/native-builds/Cue-Android-001e285.apk` and `../qa/native-builds/CueSetup-3a53a9e.exe`. They are not in this GitHub backup. Download hashes matched previously, but the deployed page, another-PC installer acceptance, in-place updates and installed-app update notice still need testing. Cloudflare R2 is not used.

Manual workflows for source `39669bb` succeeded. The new local QA files are `../qa/native-builds/Cue-Android-39669bb.apk` (build code 14, SHA-256 `6C07FC8237E3D734939566315F5F039A8E9FF8871013AC868858178D6FB18A98`) and `../qa/native-builds/CueSetup-39669bb.exe` (Windows source version 0.2.0, SHA-256 `E47D50D074D24389FD69D108DA13BBD009D462C1FF25E2099705072E2C6DB11F`). The Android APK uses the same signing certificate as code 13. These local files are ready for the owner's public GitLab upload; the currently advertised download links have **not** changed. CI success and matching signatures do not establish phone or Windows upgrade acceptance.

The reports directory also contains the four individual Word reports. The documentation directory includes editable Markdown sources for all three guides. Keep the original blank CSV evidence register and use a copy when recording results.

The full earlier development-history manual is preserved at ../history/2026-10-06/private-docs/deliverables/Cue_Private_Development_and_Maintenance_Manual.docx. It contains historical reasoning, examples and defence material; the current manual supplies operational corrections and points back to that history. Other dated copies in `../history/` are rollback snapshots. Open them only when tracing an earlier claim or recovering a previous version; they are not additional current deliverables.

The linked Word reports and guides, this index, the blank evidence template and the two evidence notes are backed up in the private Cue GitHub repository. The older ZIP, editable Markdown guide sources, completed evidence, screenshots, QA and dated history remain local. See ../README.md for archive locations and maintenance rules.
