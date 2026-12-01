# Routing log evidence

| Case | Chosen | Final | Fallback | Status | Rationale |
|------|--------|-------|----------|--------|-----------|
| type:swarm | swarm | swarm | False | done | Three independent language summaries with no dependency between them; each can be written simultaneously without reference to the others. |
| type:hierarchical | hierarchical | hierarchical | False | done | This is a single multi-part deliverable where components must be built in order: the agenda must be designed first, then exercises scaffolded to match each session, and finally a capstone project that builds on all prior learning. |
| type:collaborative | collaborative | collaborative | False | done | This is a security, financial, and legal compliance decision (PCI-DSS, data breach liability, cost trade-offs) where a wrong choice could expose the startup to regulatory penalties, fraud liability, or reputational damage. It requires debate and peer review across security, legal, and financial perspectives. |
| fallback | collaborative | hierarchical | True | done | This is a security, financial, and legal compliance decision (PCI-DSS, data breach liability, cost trade-offs) where a wrong choice could expose the startup to regulatory penalties, fraud liability, or reputational damage. It requires debate and peer review across security, legal, and financial perspectives. |
