# Examples

Runnable scripts, one or more per feature. Run them from the project root with the project's virtual environment (`.venv\Scripts\python` on Windows). They use live Yahoo data, so they need internet, and they use a temporary database unless you pass a file name.

| Script | Shows | Tasks |
|---|---|---|
| [demo.py](demo.py) | Instrument list, Yahoo source, repository: fetch a few symbols, store, query | 6, 7, 8 |
| [history_demo.py](history_demo.py) | Full history load with per-instrument progress and a failure report | 9 |

```bash
.venv/bin/python scripts/examples/demo.py
.venv/bin/python scripts/examples/history_demo.py
```

When a task is finished, its example is added or updated here and listed in the table above.
