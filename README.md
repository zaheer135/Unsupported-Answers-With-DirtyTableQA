# DirtyTableQA

How does a missing, repeated, or contradictory record change the answer that a table supports? DirtyTableQA pairs a clean table with an edited version, asks the same question about each, and scores a model’s response against both references. This repository contains the benchmark generators, scoring code, released response traces, results, and a Google Colab notebook.

[Open the notebook in Google Colab](https://colab.research.google.com/github/zaheer135/Unsupported-Answers-With-DirtyTableQA/blob/main/DirtyTableQA_Colab.ipynb) · [Download the repository ZIP](https://github.com/zaheer135/Unsupported-Answers-With-DirtyTableQA/archive/refs/heads/main.zip) · [Read the results guide](DirtyTableQA-1.0.0/results/FIELD_GUIDE.md)

## Run in Google Colab

1. Open the notebook linked above. Choose a CPU runtime.
2. Choose **Runtime → Run all**. The notebook loads the project, verifies the archived responses and displays results by model, defect and severity. With a local project ZIP, you can also open Colab, choose **File → Upload notebook**, open the included notebook, and select the project ZIP if prompted.
3. The last cell creates `DirtyTableQA_results.zip`. In Colab, open **Files** in the left sidebar and download it. The archive includes the reproduced tables and four figures. Fresh model inference is a separate, optional workflow.

## Run on your computer

Use Python 3.9 or newer. Download and extract the repository ZIP, open a terminal in the folder containing `reproduce.py`, and run the following command. On Windows, `py` can be used in place of `python`.

```bash
python reproduce.py
```

This offline command verifies the benchmark and produces four CSV summaries in `reproduced_results/`. To regenerate the figures as well, run:

```bash
python -m pip install -r requirements-figures.txt
python reproduce.py --figures
```

## Benchmark design

| Component | Coverage |
| --- | --- |
| Development track | 48 WikiTableQuestions tables and 1,152 paired interventions. This track supplies the development and validation cases. |
| Main experiment | Four project-held-out SQLite databases from Spider and BIRD. Each contributes a lookup and a two-key displayed-row sum. |
| Defects | Missing, duplicate, or conflicting records. Low severity affects one of eight original keys. High severity affects three. |
| Model inputs | CSV and JSON, each crossed with direct and verification prompts. Identical clean inputs within each setting share a response. |
| Models | Four local GGUF checkpoints and one hosted Qwen3-14B configuration. Each has 192 edited-table returns. |
| Primary evaluation | One integer or `UNANSWERABLE`. An input-faithful error matches the altered table while differing from the clean reference. An unsupported number contradicts the displayed evidence or asserts a number when the question has no unique answer. |

For example, suppose a clean ledger contains one row for A with value 10 and one for B with value 20. In the edited ledger, the row for B appears twice. For a question that sums **every displayed row**, 50 is an input-faithful error relative to the clean total of 30. Answering 30 on the edited ledger is unsupported under that counting rule. For a **lookup of B**, both reports agree on 20, so the duplicate preserves the answer.

## Released results

Five models produced 1,120 distinct primary responses, including 960 edited-table responses. The two primary rates divide the outcome count by all returned edited-table responses in that group.

| Model | Edited responses | Input-faithful errors | Unsupported numbers | Format errors |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5-0.5B-Instruct | 192 | 0 | 160 | 0 |
| Qwen2.5-3B-Instruct | 192 | 0 | 91 | 9 |
| Llama-3.2-1B-Instruct | 192 | 0 | 0 | 192 |
| SmolLM2-1.7B-Instruct | 192 | 0 | 0 | 192 |
| Hosted Qwen3-14B | 192 | 1 | 59 | 28 |
| **Total** | **960** | **1 (0.10%)** | **310 (32.29%)** | **421 (43.85%)** |

The remaining 228 responses comprise 96 numbers supported by both references, 76 justified abstentions, and 56 unnecessary abstentions. Every edited-table response from Llama and SmolLM2 failed the required output format, so their unsupported-number rates alone cannot establish factual accuracy. Results describe these questions, databases, model configurations, and scoring rules.

![Input-faithful error, unsupported-number and format-error rates by model](docs/model-metrics.png)

[Per-model counts](DirtyTableQA-1.0.0/results/model_totals.csv) · [Defect and severity](DirtyTableQA-1.0.0/results/defect_severity.csv) · [By model, operation, defect and severity](DirtyTableQA-1.0.0/results/model_defect_severity.csv) · [By serialization and prompt](DirtyTableQA-1.0.0/results/all_strata.csv) · [Paired comparisons](DirtyTableQA-1.0.0/results/paired_differences.csv)

## Rebuild inputs or run new models

From the repository root:

```bash
cd DirtyTableQA-1.0.0
python wtq/build.py
python wtq/verify_build.py --file wtq/data/cases.jsonl
python relational/build.py --db-dir source_databases
```

The WikiTableQuestions build uses bundled rows. The relational build downloads four pinned SQLite snapshots on first use and verifies their SHA-256 digests. To run fresh local inference, obtain the model weights listed in the model manifest and the matching llama.cpp runtime. The hosted run requires an available worker. The full instructions include commands for each runner and scorer.

| What you need | Where to find it |
| --- | --- |
| Full reproduction instructions | [Release guide](DirtyTableQA-1.0.0/README.md) |
| Source database queries, hashes and model IDs | [Source manifest](DirtyTableQA-1.0.0/relational/sources.json) and [model manifest](DirtyTableQA-1.0.0/relational/models.json) |
| Injection, prompts and scoring | [Defect generator](DirtyTableQA-1.0.0/relational/build.py) and [experiment code](DirtyTableQA-1.0.0/relational/experiment.py) |
| Local and hosted inference | [Local runner](DirtyTableQA-1.0.0/relational/run.py) and [hosted runner](DirtyTableQA-1.0.0/hosted/run_hosted.py) |
| Evidence for each score | [Public parsed outputs](DirtyTableQA-1.0.0/results/outputs_public.csv), [reference answers](DirtyTableQA-1.0.0/results/reference_answers.csv) and [paired labels](DirtyTableQA-1.0.0/results/paired_labels.csv) |
| Supplementary analyses | [Terminal-line parser sensitivity](DirtyTableQA-1.0.0/results/terminal_line_sensitivity.csv) and [constrained decoding protocol](DirtyTableQA-1.0.0/constrained/PROTOCOL.md) |

The response trace includes hashes, parse classes and eligible parsed answers. Full free-form response text is excluded. The supplementary constrained-decoding experiment contains 112 additional responses and has its own analysis. The four public projections provide enterprise-style tasks. Generalization to production databases requires further study.

## Authors, citation and reuse

Harini Kallail led the LLM experiments, analysis and manuscript. Sai Deepak Khetal built the defect-injection pipeline and versioned the dataset. Sai Kalyan designed the stress-testing protocol and reproducibility checks.

Use the [citation metadata](CITATION.cff) to cite the software. Original code is provided under the [MIT License](LICENSE). Adapted WikiTableQuestions data and annotations retain [CC BY-SA 4.0 and source attribution](DirtyTableQA-1.0.0/wtq/source/README.md). Model weights and the upstream relational databases retain their own terms.
