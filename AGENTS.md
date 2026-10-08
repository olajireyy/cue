# Documentation maintenance

When changing Cue behavior, configuration, deployment, integrations, notifications, schema, or operating procedures, update the relevant sections of README.md and README_HANDOVER.md in the same change. Do not rewrite unrelated documentation or describe unverified deployment/device behavior as tested.

The canonical local reports and private guides are in private-docs/current/. Read private-docs/README.md before editing them. If these local files are present, update the affected editable guide sources alongside relevant code changes, regenerate changed Word guides with private-docs/tools/build_current_guides.py, and render/inspect changed documents. Preserve the existing version in a dated history directory before modifying deliverables. Refresh current/FILE_REGISTER.json with private-docs/tools/register_current.py after final verification.

When code changes affect an academic report, record the affected claims in current/evidence/CHANGE_NOTES.md. Revise and repackage the report when authorized by the task; do not silently modify historical measurements, placement activities, screenshots or test dates. State pending evidence explicitly. If private files are absent in a clone, report that limitation without creating substitute private history.

The private Cue GitHub repository backs up only the explicit current-document allowlist in .gitignore: the four current Word reports, three current Word guides, and the current index, evidence checklist, change notes and blank evidence template. Before pushing, verify the repository is private and inspect the staged path list. Never add dated history, editable private guide sources, report ZIPs, completed evidence, source conversations, QA, credentials, session data, or runtime state. The local history and file register are not part of this Git backup.

Use reversible archival moves for report cleanup, with a source-to-destination manifest. Do not delete runtime databases, credentials, backups, sessions, dependencies or build outputs merely because Git ignores them. Explain which items are reproducible and which preserve unique state.
