# Release gates
- Run SQLite and PostgreSQL integration suites against disposable databases.
- Verify Google callback, SMTP and Telegram with dedicated test accounts.
- Configure a single research worker and a notification scheduler sharing the production database; do not provision paid infrastructure without approval.
- Verify mobile rendering and access controls.
- Review notification uncertain reservations manually before retrying.
- Operator audit currently covers reviewer decisions, review publication/rejection and interrupted mission requeue. Shared operator key does not identify individual operators. Provider counters record outcomes without request contents or credentials.
- Keep free-only model routing and zero max price restrictions.
- Preserve existing database and prepare rollback before deployment.
