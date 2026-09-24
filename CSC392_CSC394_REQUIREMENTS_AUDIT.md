# Cue: CSC 392 and CSC 394 requirements audit

## Verdict

Cue is suitable as one combined project for CSC 392 and CSC 394. It is already a substantial full-stack system rather than a mock-up: it has authentication, message ingestion, deterministic natural-language extraction, review and scheduling workflows, alarms, notification delivery, responsive web interfaces, native mobile projects, a relational data model, migrations, transactions, and automated tests.

The software implementation is strong enough for CSC 392. The database is substantial enough for CSC 394, but its schema needs a focused academic hardening pass before the database report is written. The required course reports, ERD, normalization analysis, data dictionary, architecture diagrams, test evidence, presentation, and defence notes have not yet been produced.

## Proposed academic title

**Cue: A Cross-Platform Message-Based Meeting Detection and Intelligent Reminder Management System**

## Problem and solution

People miss meetings because invitations and schedule changes are buried in WhatsApp groups and email threads. Cue captures permitted messages, identifies date, time, title, source, sender, and location information, asks the user to review uncertain events, creates reminders, and delivers alarms through web, desktop, Android, and iOS channels.

Cue uses deterministic text processing and rules. The report should call this natural-language extraction or rule-based NLP unless a trained machine-learning model is added later.

## CSC 392: software project

| Requirement | Current evidence | Status |
|---|---|---|
| Build working software | React and TypeScript frontend, Django backend, worker, Playwright WhatsApp connector, email scanner, Web Push, Capacitor Android and iOS projects | Implemented |
| Define a real problem | Missed events hidden in conversational messages | Implemented; formal problem statement still needed |
| Explain features | Dashboard, Inbox review, Schedule, Rules, Integrations, Settings, search, duplicate handling, alarm preferences, snooze and dismiss | Implemented |
| Explain architecture | SPA, API, relational database, ingestion pipeline, worker, notification providers, native clients | Implemented in code; architecture diagrams missing |
| Explain framework choices | React for responsive stateful UI; Django for authentication, ORM and transactions; Capacitor for shared mobile UI; Playwright for the prototype WhatsApp connector | Rationale needs to be written |
| Demonstrate operation | Direct scan, email and WhatsApp ingestion, approval, auto alarm, alarm overlay, push actions and schedule editing | Mostly implemented; live production and device acceptance tests remain |
| Testing | 91 Django tests plus a successful TypeScript and Vite production build | Implemented; results table and screenshots missing |
| Project report | Chapters, figures, references and appendices | Missing |
| Presentation and defence | Demo script, slides and prepared answers | Missing |

### Best code sections to understand for the defence

1. `dashboard/services.py::ingest_message` — validates and stores a message, extracts events, handles duplicates and updates, records evidence, and schedules reminders inside a database transaction.
2. `cue/extractor/meeting_parser.py::extract_meetings` — converts message text into structured meeting candidates.
3. `dashboard/services.py::schedule_reminder` — creates a reminder safely for a confirmed future meeting.
4. `dashboard/management/commands/cue_worker.py` — continuously scans email and dispatches web, native, and desktop notifications.
5. `dashboard/push_notifications.py` and `dashboard/native_push.py` — build and deliver platform-specific notifications.
6. `frontend/src/hooks/useAlarms.ts` and `frontend/src/components/AlarmModal.tsx` — manage the in-app continuous alarm, snooze, and dismissal flow.

## CSC 394: database project

### Current relational entities

- Django `User`
- `UserPreference`
- `EmailAccount`
- `Message`
- `Meeting`
- `MeetingEvidence`
- `Alarm`
- `MeetingNotification`
- `PushSubscription`
- `NativePushDevice`

### Main relationships

- User has one UserPreference.
- User has many EmailAccounts, Messages, Meetings, PushSubscriptions, and NativePushDevices.
- Message can produce many Meetings through `source_message`.
- Message and Meeting also form a many-to-many evidence history through MeetingEvidence.
- Meeting has many Alarms.
- Meeting has one durable MeetingNotification.
- Meeting can reference another Meeting for duplicate or conflict review.

### Existing database strengths

- Sixteen versioned Django migrations are applied.
- Foreign keys define ownership and lifecycle behavior.
- A unique ingestion key prevents repeat ingestion of the same external message.
- A composite unique constraint prevents duplicate MeetingEvidence rows.
- Push endpoints and native device tokens are unique.
- Critical ingestion, confirmation, dismissal, merge, and approval operations use transactions.
- Matching uses row locking to reduce duplicate creation during concurrent ingestion.
- Query code uses `select_related` and `prefetch_related` in important list and delivery paths.
- The application supports SQLite for a single-container beta and PostgreSQL through `CUE_DATABASE_URL`.

### Schema work required before the CSC 394 report

1. Convert stored date and time strings to `DateTimeField`, especially Message timestamps, Meeting start/end timestamps, and Alarm reminder/delivery timestamps.
2. Replace integer alarm flags with a Boolean or explicit status field and acknowledgement timestamp.
3. Add database check constraints for meeting status, notification kind, platform, alarm sound, and snooze values.
4. Add indexes for common filters such as `(user, status, starts_at)`, `(meeting, triggered, remind_at)`, message processing state, and active email accounts.
5. Add a uniqueness rule for an alarm's meeting and reminder time.
6. Encrypt email app passwords at rest or replace them with encrypted provider credentials.
7. Remove nullable ownership from production user-scoped records after migrating legacy rows.
8. Normalize trigger and ignore keywords into child rows if the report claims strict first, second, and third normal form. Document JSON device delivery state as a deliberate operational tradeoff or normalize it too.
9. Choose the Django ORM schema as the authoritative implementation. The older direct-SQL module under `cue/storage/database.py` should be documented as a prototype or removed from the production architecture to avoid presenting two competing persistence layers.
10. Create the ERD, relational schema, data dictionary, normalization walkthrough, representative SQL queries, backup procedure, and database test evidence.

## Production and device items that are still external

- A public server deployment and final HTTPS address.
- Firebase configuration and an Android service account for remote Android notifications.
- APNs credentials, Apple signing, and physical iPhone testing.
- JDK 21 and a signed Android release build.
- Physical tests for locked screens, reboot, offline recovery, Focus/Do Not Disturb, exact alarm access, and notification revocation.
- Production monitoring, backups, privacy policy, terms, support information, and data deletion instructions.

These are launch requirements. They do not prevent Cue from being accepted as a software and database project if the prototype is demonstrated honestly and the limitations are documented.

## Required academic artifacts

### CSC 392 report

1. Introduction and background
2. Problem statement
3. Aim and measurable objectives
4. Scope and limitations
5. Review of related reminder and calendar systems
6. Requirements analysis
7. Use cases and system architecture
8. Technology choices
9. Implementation of the ingestion, extraction, review, and alarm flows
10. Testing and results
11. Deployment and user guide
12. Conclusion and future work

### CSC 394 report

1. Database problem and requirements
2. Business rules
3. Entity discovery
4. Conceptual ERD
5. Logical relational schema
6. Normalization from unnormalized data through 3NF
7. Data dictionary
8. Keys, constraints, indexes, and referential actions
9. Physical implementation in PostgreSQL or SQLite
10. CRUD, joins, aggregates, transactions, and query examples
11. Security, concurrency, backup, and recovery
12. Database tests and conclusion

### Defence package

- Ten to fifteen presentation slides
- A five-minute reliable demo route
- Architecture and ERD figures
- A prepared explanation of `ingest_message`
- A prepared explanation of one database transaction and one relationship
- Test result screenshots
- Honest limitations and future improvements

## Recommended order of work

1. Harden and migrate the database schema.
2. Generate the ERD, relational schema, normalization analysis, and data dictionary.
3. Write the CSC 394 report while the database decisions are fresh.
4. Produce the software architecture, use cases, requirements, and CSC 392 report.
5. Complete server deployment and physical Android acceptance testing.
6. Prepare slides, demo data, and defence questions.

