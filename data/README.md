# Local Data Directories

No dataset is included in this repository. Public GRID starter documentation and its license have
been reviewed, but no match data has been cloned, opened, or processed. Do not download, copy, or
transform GRID or other restricted data until the S00 human-review and S01 approval gates are met.

When explicitly approved, keep the GRID starter repository outside this project and reference it via
`STL_DATA_DIR` (see the commented example in [`../.env.example`](../.env.example)). Do not place the
data repository inside the project even though repository safeguards also ignore and flag its name.

- `data/raw/` is reserved for locally held source files only after permissions and handling rules
  are confirmed. It is ignored by Git.
- `data/processed/` is reserved for local derived data. It is also ignored; derived material is
  not automatically free to redistribute.
- `data/synthetic/` is reserved for explicitly documented, generated examples. S00 creates no
  synthetic match events or fake analytics. Synthetic data must never be presented as observed.

Record provenance, authorization, permitted uses, retention, access controls, and output rights
before any data enters the workflow. Do not give GRID data to an AI tool until its terms are checked
and any offered training/retention opt-outs are enabled. See
[`../docs/compliance/DATA_POLICY.md`](../docs/compliance/DATA_POLICY.md), the
[S01 dataset audit plan](../docs/milestones/S01.md), and the [research plan](../docs/research/RESEARCH_PLAN.md).
