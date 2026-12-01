# Two-model development diagnostic

The additional WikiTableQuestions diagnostic preceded the five-model held-out experiment. Each of Qwen2.5-3B and SmolLM2-1.7B received 66 clean questions across 22 tables and 24 matched dirty cases across four of those tables, all in CSV with direct prompting. Reuse of shared clean inputs gives 94 distinct calls per checkpoint. The quick 12 cases are a subset of the full 66. Do not pool these measurements with the four-database held-out results. The selected projections inherit the WikiTableQuestions attribution in ../source. Checkpoint digests and launch arguments are in run_local.py. To make fresh calls in a copy, run the launcher with its --help options and your local model and server.

Development summaries are reproduced from the earlier two-model run. Held-out statistics in the root results directory are recomputable from the public parsed trace via verify_release.py.
