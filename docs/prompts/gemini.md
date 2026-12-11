# Antigravity Prompts — CS 2242 Final Project

> **Note on log coverage:** The exported Gemini/Antigravity and Codex prompt logs primarily cover December 2026 (plus one early-November Codex session from November 4–5); earlier November development logs were lost and could not be exported. See [key_prompts_and_results.md](key_prompts_and_results.md) for a curated summary of key prompts, LLM outputs, and how each change was verified.

All preserved user prompts sent in Antigravity conversations associated with this project (`cs2242-load-balancing-message-budget`), in chronological order.

---

## Conversation 1: Reviewing Draft Writing And Notation
- **Conversation ID:** `7e836d82-3738-4c9d-819b-c1b66889de4e`
- **Created:** `2026-12-10 07:57:29 -05:00` (`2026-12-10T12:57:29Z`)

### Prompt 1 (`2026-12-10 07:57:29 -05:00`)
> Is this well written? What critiques do you have? Is this understandable at a CS undergraduate level? Is all of the notation clear and consistent?

---

## Conversation 2: Final Report Review for CS2242
- **Conversation ID:** `9d8fbf42-6a75-4aba-aadf-3ba22516bac3`
- **Created:** `2026-12-10 16:31:23 -05:00` (`2026-12-10T21:31:23Z`)

### Prompt 1 (`2026-12-10 16:31:23 -05:00`)
> Can you do a read over the final report? This is for a CS2242 graduate class in Probabilistic Algorithms. It should be 12-16 pages minus the appendix. Does it read well? Is the important information highlighted or buried in the appendicies? Anything redundant or hard to read?

### Prompt 2 (`2026-12-10 16:36:38 -05:00`)
> fix this?
> Page 13 contains “Figure ??”.
> Figure 3 floats onto a mostly empty page after the conclusion. Move it into the prototype discussion and enlarge its labels.
> Section 9 names Shinjuku and Perséphone without introducing or citing them; the bibliography still contains the unused vLLM references.

### Prompt 3 (`2026-12-10 16:41:39 -05:00`)
> Export all my prompts for this final project into docs/prompts-antigravity.md


## Conversation 3: Load Balancing Report Review and Microsecond Dispatcher Prototype
- **Conversation ID:** `fe46ff90-0aae-47fa-9c7c-f37b6dab4d85`
- **Created:** `2026-12-09 22:40:54 -05:00` (`2026-12-10T03:40:54Z`)

### Prompt 1 (`2026-12-09 22:40:54 -05:00`)
> Can you pull the latest and then checkout whatever branch has the latest push. Can you analyze my report? It seems a little weak. Are there any CS systems or schedulers that i could improve with my queue theory results?

### Prompt 2 (`2026-12-09 22:49:17 -05:00`)
> please create a new work tree called `dispatchers` and implement number 1

### Prompt 3 (`2026-12-10 07:30:11 -05:00`)
> What were the results and waht was the experiment?

### Prompt 4 (`2026-12-10 07:41:19 -05:00`)
> How would I replace the vLLM section with these results and to set the stage?

### Prompt 5 (`2026-12-10 07:50:11 -05:00`)
> What is your opinion on this critique?
> Before presenting this as hardware validation, address these issues:
> The mailbox has a C++ data race. The worker writes an ordinary payload_ while the dispatcher can read it concurrently. Retrying after checking a sequence counter does not make those accesses legal under the [C++ memory model](https://eel.is/c++draft/intro.races). Correct this and rerun the measurements before calling the implementation “race-free.”
> The medians conceal important slow runs. For bounded-noise lognormal jobs, the advertised p99 comparison is 1,075 versus 1,785 µs, using medians across five runs. Averaging the five per-run p99 values instead gives 1,674 versus 1,612 µs—the ordering reverses. Both summaries should be visible.
> “Fixes completion-trigger blindness” needs an ablation. completion_ack routes by estimated counts; work_overrun routes by predicted work. Their difference does not isolate checking during execution. Compare the same work policy with mid-request checks enabled and disabled.
> Use narrower metric names. The reported rate excludes final queue-drain time, so it does not establish sustained completed throughput. Message counts are logical protocol costs, not measured cache-coherence transactions.
> The timing windows are very short: approximately 0.1 seconds per run. Longer runs are particularly important given the observed outliers.
