# DirtyTableQA 1.0.0

DirtyTableQA measures how a table defect changes an answer under a specified question. It scores each response against both the clean reference and the evidence in the displayed table. Version 1.0.0 accompanies the five-model experiment on four project-held-out Spider and BIRD databases. The WikiTableQuestions track is an additional development and validation resource.

## Start with the results

Open results/model_totals.csv for the main counts. results/model_defect_severity.csv gives the two error rates for each model, operation, defect and severity. results/all_strata.csv also separates input format and prompt strategy. results/paired_labels.csv preserves paired case IDs and clean/dirty outcomes. Results are sensitive to the required one-integer-or-UNANSWERABLE response format. The denominator in the two primary rates is every returned dirty response; unsupported_per_numeric conditions on a parseable numeric response. Missing numeric denominators are marked NA.

## Reproduce the released summaries offline

Use Python 3.9 or later. No model, database server, application account or API key is needed for this step.

    python verify_release.py

The verifier checks the file digests, the pair structure and all six mutually exclusive scoring outcomes against the per-model and per-condition counts. outputs_public.csv stores a hash of each original visible response, its strict parse class and the parsed answer when available. Free-form model text is excluded from the public trace. A format violation cannot be interpreted as evidence of factual accuracy.

## Rebuild the data and rerun models

From the release root, run the following commands with a local directory for the four checked SQLite source snapshots. build.py fetches missing snapshots from the URLs in relational/sources.json and validates every input digest. It writes relational/cases.jsonl. This recreates 48 pairs (96 case records, 56 distinct model inputs in a setting). The source database binaries are obtained from the original distributors.

    python relational/build.py --db-dir source_databases

The local launcher requires the pinned Q4_K_M weights in relational/models.json and the llama.cpp b5046 chat server. MODEL is one of q05, qwen, llama or smol. Use four threads to match the reported local settings.

    python relational/run.py MODEL --gguf /path/to/model.gguf --server /path/to/llama-server --threads 4

For the hosted extension, run hosted/run_hosted.py against the same cases. The service advertises a worker model alias, and its backend availability may change. The collector sends public table projections and a question, stores the first visible response per prompt and logs unsuccessful requests separately. A new run writes to a new output directory.

    python hosted/run_hosted.py --benchmark relational --output hosted_run
    python hosted/score_study.py --benchmark relational --hosted hosted_run/responses.jsonl --output new_results

The final command uses the four independently regenerated local raw result sets in relational/raw as well as the hosted response file. The results/hosted_ledger.csv file records response-level times, finish reasons and reported token use. The previously frozen local-only analysis remains available in relational/analyze.py.

The WikiTableQuestions pairs are supplied in wtq/data/cases.jsonl. To regenerate and verify them locally, run the following commands.

    python wtq/build.py
    python wtq/verify_build.py --file wtq/data/cases.jsonl

This dataset contains 48 source tables and 1,152 distinct paired interventions. Use wtq/source/README.md for the original snapshot, license, attribution, filters and row/column derivation. The research questions were generated for DirtyTableQA. A clean snapshot supplies an operational reference, not an external factual guarantee.

## File and rights information

Original code is provided under the MIT license in LICENSE. WikiTableQuestions-derived content retains the accompanying CC BY-SA 4.0 attribution and license. Relational source tables and model weights retain their own terms. The scripts and manifests permit source reconstruction without redistributing SQL database binaries or model weights. Reported outcomes, dates and model IDs are available with the benchmark. For a version-specific reference, cite DirtyTableQA v1.0.0, 25 November 2026, and the release URL in CITATION.cff.

## Design limits

Four public database projections each contribute one lookup and one two-key row sum. Three defect mechanisms are tested at two nested levels of severity. A missing lookup target or conflicting reports make the answer unidentifiable. The row-sum contract includes repeated or conflicting matching rows, with zero contribution from missing rows. Severity always changes one or three of eight original keys. For lookups, both levels affect the requested key once. Further interventions on unrelated keys, joins, free-form semantic evaluation and generalization to production workloads require separate study. The hosted extension was run after local results were known. Serving mode and model identity vary together.

## Terminal-line sensitivity

A secondary analysis recovers a malformed reply only when its last nonempty line consists of a single integer or abstention, optionally wrapped in bold, optionally followed by a period or introduced by a literal answer label. Labels are case-insensitive in this sensitivity analysis. The regular expression is in hosted/format_sensitivity.py. The terminal_answer column in the parsed trace permits rescoring. The totals appear in results/terminal_line_sensitivity.csv. This deterministic check can miss claims inside prose or capture an intermediate number on the last line. It does not replace the primary exact-output protocol or amount to human semantic judgment.

The supplementary wtq/development_diagnostic folder records the earlier separate two-model experiment on 22 tables and a four-table matched subset.

## Supplementary constrained decoding

The two local checkpoints that returned only format errors in the primary dirty set were also tested in one complete CSV/direct setting using a grammar that permits a numeric answer or abstention. The 112 new response records from two model configurations form a separate experiment. Its frozen protocol, runner and scorer are in constrained/. See results/constrained_counts.csv and results/constrained_trace.csv. The primary 1,120 responses exclude this additional experiment. The results directory includes the matched original unconstrained CSV/direct outputs, identified by their common request hashes in outputs_public.csv. Rebuilt relational inputs and verified local weights can be supplied to constrained/run.py, followed by constrained/score.py.

## Rebuild the paper figure and tables

With matplotlib installed, run python analysis/paper_results.py --output paper_results to regenerate the LaTeX result tables, summary sentences and PDF heatmap directly from the CSV files. The offline evidence verifier requires only the Python standard library.

To regenerate the complete set of results from visible local and hosted responses, run the exporter shown below after generating all four local baselines and both supplementary constrained runs.

    python analysis/export_results.py --benchmark relational --hosted-run hosted_run --constrained-run constrained_run --output rerun

The benchmark directory must contain the reconstructed cases, models.json, experiment.py and the four local models' raw/ outputs. The hosted and constrained inputs must be separate output directories produced by their respective runners.
