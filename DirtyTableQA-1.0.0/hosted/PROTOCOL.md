# Hosted extension of the frozen relational task

On 25 November 2026 the public AI Horde OpenAI-compatible endpoint advertised koboldcpp/Qwen3-14B. A successful initial CSV/direct request on the frozen cases established connectivity and was counted once. The same alias and scoring contract were used for all four configurations. The earlier local results were already known. This extension was not independently preregistered.

For each SHA-256 prompt hash, the collector records the first valid service return with matching model alias and a visible text field. The request specifies temperature 0 and max_tokens 48. The public gateway and volunteer worker may differ from the local llama.cpp implementation, including processing of reasoning and token limits. Backend digest and stability cannot be independently verified. Routine network failures are logged and retried. No response body is inferred from an error. The public metadata file reports the number of failed attempts and successful responses. Output hashing uses the untrimmed visible string in UTF-8. Numeric scoring trims exterior whitespace.

The public parsed trace contains one record per model and unique message hash. Both empty text and noncompliant prose count as format errors. A shared clean reference can link to six different dirty inputs. The private editorial trace retains visible responses and request metadata. Provider-internal reasoning is not part of the evidence.

Public API documentation: https://github.com/Haidra-Org/AI-Horde

The response-level ledger records the worker-reported finish reason and token usage together with request and completion times and the validated alias. One successful connectivity check was imported when launching the full run. Its completion timestamp records import time. The collector resumed a partial run later the same day. Successful cached hashes were retained and each appears once. Counts of network failures describe the recorded attempts.
