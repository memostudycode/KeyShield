# Security policy

KeyShield is a local helper, not a guarantee that every credential will be detected.
Its detector combines known prefixes, payload constraints, and an entropy heuristic.
This reduces common prose matches but cannot identify unknown formats or reliably
distinguish every random-looking identifier from a credential; false positives and
false negatives remain possible.

The file monitor reports findings; it does not prevent edits or uploads. Binary,
oversized, and unreadable files may be skipped and are reported as such. The Git
pre-commit hook blocks commits only when it is installed and the scanner package is
available to the Python interpreter Git invokes. Review staged content and use an
independent secret scanner before publishing sensitive repositories.

The web interface sends pasted text to the local FastAPI process for masking. By
default, run the server on `127.0.0.1`; do not bind it to a public or shared network
unless you have added appropriate access controls.

Report suspected vulnerabilities privately to the repository maintainers before
publishing details.
