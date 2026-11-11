# Reports and private documentation

This directory is the entry point for the owner's reports and private documentation. A curated set of current Word reports, Word guides, and blank/current evidence notes is backed up in the **private** Cue GitHub repository. Dated history, editable guide sources, completed evidence, QA and local state remain only on the owner's computer. Keep the repository private before cloning or sharing it.

## Current files on the owner's computer

Open `private-docs/current/` from the repository root.

| Local location | Contents and status |
| --- | --- |
| `current/reports/` | Four corrected course reports and a dated ZIP rebuilt from the current reports and blank evidence files; earlier versions are in dated history |
| `current/documentation/` | Current private maintenance manual, notification setup guide and project defense guide, with editable Markdown sources |
| `current/evidence/` | Evidence checklist, blank register, and dated update notes; pending evidence is not a passed test |
| `current/FILE_REGISTER.json` | Local file hashes and sizes for checking the current package |
| `history/2026-10-06/` and dated `history/2026-10-07-*` / `history/2026-10-08-*` | Previous reports, guides, packages and source records preserved with manifests, including the pre-Windows-notification report revision |
| `qa/` | Local rendering and validation outputs, not submission files |
| `tools/` | Current local document builder and inventory tools |

The current report names are:

- `CSC392_Cue_Message_Based_Event_Detection_and_Reminder_Management_Jibril_Olajuwon_Olajire.docx`
- `CSC394_Cue_Relational_Database_Design_and_Implementation_Jibril_Olajuwon_Olajire.docx`
- `CSC396_Practical_Application_of_Data_and_Information_Presentation_Skills_Jibril_Olajuwon_Olajire.docx`
- `CSC398_Student_Industrial_Work_Experience_Scheme_Jibril_Olajuwon_Olajire.docx`

The 11 November ZIP is the current local report package and is not part of the GitHub backup. It contains the four current reports, the CSC394 Appendix C SQL exercise script and a context README. CSC392 and CSC394 were revised to describe the actual overlooked-message and reminder-setup problem, the implemented detection-to-reminder workflow, and the owner-verified phone alert result (alert received and sounded in the tested setup); CSC398 SIWES placement activities remain unchanged. Use the loose current Word reports and guides for future edits. The current CSC392 and CSC394 reports contain dated implementation updates; historical September measurements, Office practical work and SIWES placement activities are preserved. The updated package includes a short context README and the Appendix C SQL exercise, but no source tree or private owner guides. Check the evidence checklist before submission.

Older files labelled final, corrected or updated inside `history/` are historical versions, not the current submission set. They are kept for rollback and for tracing how report claims changed; they are not needed to run Cue or to submit the current report set. Start at `current/README.md` and ignore `history/` unless you need an earlier version. Historical scripts may contain old absolute paths; inspect and adapt them before use. Do not run them against `current/` without a backup.

## Why other local files remain ignored

| Files or directories | Reason and cleanup treatment |
| --- | --- |
| `venv/`, frontend and bridge `node_modules/` | Installed dependencies; reproducible, but removing them requires reinstalling before local work |
| `staticfiles/`, `frontend/dist/`, native build outputs, `__pycache__/`, `.test_tmp/` | Generated output or caches; usually reproducible, but clean only with the relevant app/build stopped |
| `cue.db`, `email_accounts.json`, `.cue-secrets/`, `.cue-backups/`, `whatsapp_session*/`, worker locks | Local data, credentials, backups or running-process state; not spare documents and not bulk-cleanup targets |
| `wa_debug_login.png` | Private login diagnostic image; excluded from publication |
| `private-docs/history/` | Recovery and provenance for previous report revisions; not required to run Cue |

The dated history also holds several large Windows EXE snapshots and earlier report ZIPs. They are rollback material rather than current installers or submissions; the current source for the Windows app is `windows_companion/`, and new installers come from its build workflow. `qa/` contains generated page renders used to check documents, not another report set. Keep `current/` as the only day-to-day document entry point. See the root README for the map of all application folders and ignored local state.

The cleanup consolidated documentation, not runtime data. No dependencies, databases, sessions or secrets were deleted. Source code, migrations, tests, native projects and deployment configuration remain in their normal locations.

## Keeping this directory current

Follow the root `AGENTS.md`: update affected documentation with relevant application changes, date evidence accurately, preserve originals before editing reports, and refresh the local file register after document changes. Only the explicit current-document allowlist is backed up to the private GitHub repository. The local history and file register still need separate backups; Git does not automatically synchronize future edits.

For public technical instructions, read [the project README](../README.md) and [the handover guide](../README_HANDOVER.md).
