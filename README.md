# VoiceLedger

A voice-first job-to-payment assistant for independent Indian service professionals: electricians, plumbers, carpenters, mechanics and repair technicians.

Describe completed work, clarify payment, correct details naturally and confirm one coherent record. Jobs, material expenses, invoices, receipts and customer dues stay connected so a later payment settles the original invoice.

The architecture separates local AI interpretation from deterministic financial validation. Unknown values differ from zero; incurred costs differ from paid costs; a reported UPI receipt is not a verified money transfer. Mobile browsers capture speech while inference runs on the server.

See [architecture](docs/ARCHITECTURE.md) and [contribution guidance](CONTRIBUTING.md). Private workflow files, credentials and recordings are excluded from Git.
