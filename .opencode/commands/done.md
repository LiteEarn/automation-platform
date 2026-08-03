---
description: Close the current Story (verify, update roadmap and metrics, final report).
---

Execute the workflow in `.commands/commands/done.md` step by step. Verify `python -m pytest tests/ -q` is green and the review was APPROVE, update `.commands/context/roadmap.md` and `.commands/context/metrics.md`, fill `.commands/templates/report.md`, and state the next Story from the roadmap.
