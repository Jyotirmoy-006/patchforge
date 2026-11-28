# Decisions Log

Tracks verified environment, tooling, and task-design decisions with evidence across hackathon steps.

- Pipeline `.venv` uses Python `3.12.10` by explicit path (`C:\Users\Asus\AppData\Local\Programs\Python\Python312\python.exe`).
- LF line endings enforced for tracked text files via `.gitattributes` (`* text=auto eol=lf`).
- `pallets/click` base tag: `8.5.1` (annotated tag, full commit hash `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
- `pallets/click` baseline measured on native Windows (`2356 passed, 102 skipped, 31000 deselected, 1 xfailed`), provisional until reproduced inside Linux/Docker.
