# StillOnPar · Did Your Agent Regress?

[简体中文](page_ZH.md) · [Project Page](https://chatgpt.com/space/page_76b8517fa3c48191b135264d9f16df7d)

## Optional RC3 update for the Page owner · 2027-01-02 UTC

[StillOnPar](https://github.com/Firstmeridian/stillonpar/tree/main) is a tool for continuous evaluation and retrospective auditing of AI coding agents. The [0.1.0rc2 baseline](https://github.com/Firstmeridian/stillonpar/blob/main/README.md) is on `main`. [0.1.0rc3](https://github.com/Firstmeridian/stillonpar/tree/dev/rc3-evidence-reliability) is a separate Linux candidate under review in [PR #4](https://github.com/Firstmeridian/stillonpar/pull/4). Neither version has been published to PyPI.

The agent passed a test and delivered a broken exporter. You later waived one requirement. Did the delivery meet the terms in force at the time?

- [Audit](usage.md) checks the version tested, declared delivery and current evidence separately. A proven later withdrawal preserves a historical failure. If the answer has conflicting times, a new request from another session needs independent evidence that it came first.
- [Probe](probe.md) follows a fixed task. Register the comparison before collection and freeze the baseline separately. After-the-fact comparisons remain exploratory.
- [Three review groups](architecture.md) separate internal process review, internal and external blind readings, and adjudication. The same G3 session records an independent reading before seeing anonymous claims and counterevidence. Originals and corrections remain visible.

### Try the candidate

Use a new Linux directory, Python 3.11+ with venv, Bash and Git. Stop if the branch switch fails. No account, model or personal history is needed for the examples.

~~~bash
git clone https://github.com/Firstmeridian/stillonpar.git
cd stillonpar
git switch dev/rc3-evidence-reliability
git rev-parse HEAD
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
stillonpar --version
stillonpar audit --input acceptance/synthetic/evidence.json
python -I acceptance/linked/replay.py
~~~

[Examples](examples.md) include an offline HTML report with English and Chinese controls. Keep reports and evidence local. Only a separately authorized G2 packet can be shared for external review.

The [public benchmark](research/results.md) showed no speed advantage. Small [adjudication pilots](research/adjudication.md) found ties with a single review. Human savings, independent live providers and real WSL use still need evidence. [Verification and limits](handoff.md) · [Methods](research/paper.md) · [Actions](https://github.com/Firstmeridian/stillonpar/actions)

When copying this draft, use file links from the [candidate tree](https://github.com/Firstmeridian/stillonpar/tree/dev/rc3-evidence-reliability/docs). The owner maintains the external Page. This draft records proposed content only.
