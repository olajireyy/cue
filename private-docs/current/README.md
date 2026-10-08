# Current owner files

Start here. Reviewed 9 October 2026.

- Current Word reports: [CSC392 Cue software project](reports/CSC392_Cue_Software_Project_Report.docx), [CSC394 database project](reports/CSC394_Cue_Database_Project_Report.docx), [CSC396 Office practical](reports/CSC396_Office_Practical_Report_With_Screenshots.docx), and [CSC398 SIWES](reports/CSC398_SIWES_Report_With_Screenshots.docx).
- [Current private maintenance manual](documentation/Cue_Private_Maintenance_Manual.docx) — owner operations and the step-by-step native release checklist, reviewed 9 October.
- [Project defense guide](documentation/Cue_Project_Defense_Guide.docx) — architecture, likely questions, demo route and screenshot replacement map.
- [Current notification setup guide](documentation/Cue_Notification_Setup_Guide.docx) — reviewed 8 October; includes the Android APK signing transition.
- [Evidence still needed](evidence/EVIDENCE_CHECKLIST.md) and [changes since the reports](evidence/CHANGE_NOTES.md).
The local-only `FILE_REGISTER.json` records SHA-256 hashes and sizes; it is not proof of test success and is not included in the GitHub backup.

The current application source has a public `/download` page and native update-notice logic. The public links now point to Android build code 15 and Windows version 0.2.0 at GitLab commit `2dfd539bb9e5430acb2dc79ab963c4294edbfc54`. These binaries are not in the private GitHub document backup. Anonymous downloads matched the local QA hashes. On 9 October, the owner reported downloading the new APK from Cue's site and installing it over the existing Android app without uninstalling. Device version inspection, alarms after update, the installed update notice, and Windows installer acceptance remain pending. Cloudflare R2 is not used.

The **current verified public release files** are `../qa/native-builds/Cue-Android-e247005.apk` (build code 15; SHA-256 `D2174375D88EB8D7567462B8898AC14CE49C946EA5DE48B8A5D3ED90654CEEB0`) and `../qa/native-builds/CueSetup-e247005.exe` (Windows source version 0.2.0; SHA-256 `0BD9FEDA03F2823D796ECE79D53E595E4BC596220343EE79A45CA6427FCC6DDD`). Both workflows for source `e247005` succeeded. The Android APK uses the same signing certificate as the code-13 installed line. Interim source-`39669bb` binaries were moved to dated local history with a manifest to avoid confusing them with this upload set. The owner uploaded both binaries to GitLab and the public copies matched these hashes. The Cue API source pins this release and the live endpoint advertised it after deployment. The owner reports an in-place Android install from the site; installed version inspection, alarm behavior after update and Windows upgrade acceptance remain pending. CI success and matching signatures alone do not establish phone or Windows upgrade acceptance.

The **next local Android test candidate** is `../qa/native-builds/Cue-Android-3dce186-v16.apk`, built by manual workflow `37861798313` from source `3dce186`. It is version code 16, 17,303,163 bytes, SHA-256 `18121DF5FD7D6ED46772C842A1025867D30E56D23A8D6D661C71406B1A27E8D5`, with the same APK v2 signing certificate as code 15. The bundled frontend contains the required-update feature. This file has not been uploaded to GitLab, advertised by Cue, or installed and tested on a phone.

The reports directory also contains the four individual Word reports. The documentation directory includes editable Markdown sources for all three guides. Keep the original blank CSV evidence register and use a copy when recording results.

The full earlier development-history manual is preserved at ../history/2026-10-06/private-docs/deliverables/Cue_Private_Development_and_Maintenance_Manual.docx. It contains historical reasoning, examples and defence material; the current manual supplies operational corrections and points back to that history. Other dated copies in `../history/` are rollback snapshots. Open them only when tracing an earlier claim or recovering a previous version; they are not additional current deliverables.

The linked Word reports and guides, this index, the blank evidence template and the two evidence notes are backed up in the private Cue GitHub repository. The older ZIP, editable Markdown guide sources, completed evidence, screenshots, QA and dated history remain local. See ../README.md for archive locations and maintenance rules.
