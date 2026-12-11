# Local workspace security

Next Lot 1.0 is a loopback-only single-user application, not an internet-hosted or multi-tenant service. There is no verified user identity, supplier account, card processing, external API credential or automatic order delivery. Use synthetic data when sharing captures or exported evidence.

Mutations require a same-origin session-bound CSRF token; cookies are HttpOnly/SameSite Strict and Secure when served over HTTPS. Host checking and a bounded request body apply. Responses use no-store for API content, a self-only content policy, frame denial, no-referrer and MIME-sniff protection. CSRF protection does not authenticate local users or isolate another process owned by the same OS account.

All queries use bound SQLite parameters. Imports validate complete related inputs before an atomic commit. Plan changes check both source fingerprint and revision under an immediate transaction. Approved snapshots are immutable through the API. Exported text cells neutralize spreadsheet formula prefixes. A local database owner can still change records, copies and their hashes.

`.nextlot/`, `.artifacts/`, `.env*`, SQLite files, virtual environments, frontend dependencies/builds and test output are ignored. Release sources contain original code, locked dependency declarations, original fixtures, actual synthetic product captures and documentation. They do not contain a live workspace, private credentials, customer data or model weights.

For a real deployment, design authentication/authorization, backups/restores, encryption and data retention, source-system reconciliation, workload limits and monitoring for the actual environment. Those are outside this local product's tested scope.
