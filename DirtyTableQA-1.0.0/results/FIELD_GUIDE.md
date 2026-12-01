# Reading the result files

| Outcome | Meaning for an individual response |
|---|---|
| supported_correct | The returned integer equals both displayed and clean references. |
| faithful_error | The returned integer equals the displayed reference after the defect changed it. |
| unsupported_answer | The returned integer contradicts the displayed evidence or gives a number where the table admits no unique answer. |
| appropriate_abstention | The model returned the required abstention literal on an unanswerable question. |
| unnecessary_abstention | The model abstained despite a unique displayed answer. |
| format_error | The returned string failed the specified output syntax. |

The two primary counts use all dirty responses within the stated stratum. For unsupported_per_numeric, the denominator is the sum of supported_correct, faithful_error and unsupported_answer. The faithful rate conditional on an opportunity uses the dirty_returns in the changed-reference subset of opportunities.csv. Empty numeric denominators are written as NA. A high format-error rate limits any interpretation of an apparent low unsupported rate.

## Record identifiers

The pair_id links a clean and a corrupted case. Each tuple of model, format, prompt and pair_id appears once in paired_labels.csv. Each tuple of model and request_hash appears once in outputs_public.csv. A repeated clean request can support multiple matched pairs. The request hash is SHA-256 of the frozen runner's ordered message-list JSON. The raw SHA-256 is computed on the full, untrimmed visible output in UTF-8. Host-internal reasoning fields are excluded.

## Reading the paired estimates

paired_differences.csv contains dirty minus clean differences in percentage points. Each independent resampling unit is a database. The four database means were resampled as whole clusters by enumerating all 256 ordered samples of size four with replacement. The interval columns give the linearly interpolated 2.5th and 97.5th percentiles. These are exploratory finite-source sensitivity summaries.

## Extra diagnostics

terminal_line_sensitivity.csv applies a secondary parser to previously malformed replies. constrained_counts.csv concerns a separate local decoding experiment. These two analyses differ. One changes how existing text is parsed, while the other generates new outputs under a grammar and records separate responses. Each model has 48 dirty and eight clean responses in the supplementary grammar experiment.
