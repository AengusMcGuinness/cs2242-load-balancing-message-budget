# Key Prompts and Results — CS 2242 Final Project

> **Note on log coverage:** The preserved Gemini/Antigravity and Codex transcripts are from December 2026 (plus one early-November Codex session from November 4–5, 2026). Earlier November development logs were lost and are not included in the raw exports. Full preserved user-prompt logs are in [codex.md](codex.md) and [gemini.md](gemini.md).

This document summarizes seven key LLM prompts used during development, auditing, and writing of *Load Balancing on a Message Budget*, paired with concise summaries of the model outputs and how each result was independently verified or edited.

---

## 1. Protocol Fidelity & Proposal-Gap Audit

- **Tool & reference:** Codex (`codex.md`, Conversation 1, Prompts 1–2, Nov 4, 2026)
- **Key prompt:**
  > Finish the remaining original-proposal gaps: 1. Implement and evaluate faithful LSQ-Sample(d) sampling, with explicit message accounting; distinguish it from the current one-worker probabilistic approximation. Run relevant validation, update the report and README, and commit and push the work on a codex/ branch. Avoid unsupported novelty claims.
  >
  > Evaluate how faithfully the work being done follows the proposal?
- **Summary of LLM result:** Implemented faithful `lsq_sample_d` (route, increment destination estimate, then probe `d` distinct uniform workers at cost `2d` messages/job) and continuing-reminder pull (`pull_rcpb`, `pull_rcpb_c1` charging duplicate/overflow reminders), kept earlier approximations separately labeled in historical CSVs, and produced a table-by-table proposal fidelity audit (`docs/proposal_fidelity.md`) and claim-boundary audit (`docs/literature_and_novelty.md`) recommending withdrawal of unsupported novelty claims from the proposal.
- **Verification & changes made:** Verified message-count decompositions and sampling/reminder accounting via `tests/validate.cpp`, `tests/validate_pull.cpp`, and `tests/validate_final_policy_scope.py`, and adopted the narrower empirical attribution in the final paper.

---

## 2. Mitzenmacher Figure 4 Replication Audit

- **Tool & reference:** Codex (`codex.md`, Conversation 1, Prompts 8–9, Nov 5; Conversation 3, Prompts 1–3, Dec 7, 2026)
- **Key prompt:**
  > Why is the exact numerical reproduction of figure 4 so hard? It seems to repeatedly fail
  >
  > Please do just the audit
  >
  > Can you update Figure 4 to use the corrected distinct-worker sampling results?
- **Summary of LLM result:** Isolated two distinct causes: (1) stale two-choice in Mitzenmacher (2000) samples two *distinct* workers rather than sampling with replacement, and switching to distinct sampling brought stale two-choice within `0.034` of the journal curve at `T=25`; (2) the time-based policy retained an unexplained ~`0.19` (~3.5%) gap at `T=25` even after independent 600-dpi raster extractions, 27 hand-calculated snapshot unit tests, and a separate service-clock simulator (`src/time_based_reference.cpp`). Updated Figure 5 (`fig4_corrected.pdf`) to show the distinct-worker audit.
- **Verification & changes made:** Ran `tests/validate_fig4_audit.py` to confirm all 70 paired seed rows, 117 raster fits, and source PDF hashes, and explicitly reported the unresolved ~3.5% time-based discrepancy as a limitation in Section 9 and Appendix C.2 rather than hiding or tuning around it.

---

## 3. Notation, Terminology, and Undergraduate-Level Clarity Review

- **Tool & reference:** Codex (`codex.md`, Conversation 2, Prompts 24–27 & 35–38; Conversation 3, Prompts 5–6, Dec 7) and Gemini/Antigravity (`gemini.md`, Conversation 1, Prompt 1, Dec 10, 2026)
- **Key prompt:**
  > Isn't it an estimate? Why dont we use `\hat{Q}_i(t)`? Doesn't that make more sense notationally? Can you update the report to make all of the notation clearer
  >
  > Can you clarify how the worker mirrors the dispatcher's estimate and detects the error
  >
  > Is this well written? What critiques do you have? Is this understandable at a CS undergraduate level? Is all of the notation clear and consistent?
- **Summary of LLM result:** Flagged inconsistent estimate symbols, unclear phrasing around how a worker detects estimation error in MSR-ET without extra messages from the dispatcher, and internal repository/code jargon leaking into prose (e.g., unexplained `ll_total`/`alpha` labels and forward references to "Figure 4"). Suggested consistent hat notation (`\widehat Q_i`, `\widehat W_i`), a step-by-step mirroring explanation, and concrete numeric examples.
- **Verification & changes made:** Standardized notation across Table 1 and all equations, added the three-step worker-mirroring walkthrough (Section 3.3) and worked examples (Sections 2 and 3.3), and rewrote the report sections manually in my own words so every technical term is grounded and self-contained.

---

## 4. Reorganizing Results Around Compact Displays and Appendices

- **Tool & reference:** Codex (`codex.md`, Conversation 2, Prompts 56–57 & 63–65, Dec 7 & Dec 9, 2026)
- **Key prompt:**
  > Are this many tables good? Or is there a better way to present the data?
  >
  > Can you reorganize the results around two main figures and three compact tables, move the supporting tables to appendices, and rebuild, commit and push the updated report from my MacBook?
  >
  > Can you find and print actual tested values of T, K, and μ so it's clear what each curve represents? Can you just add that table right below?
- **Summary of LLM result:** Refactored the results presentation into two main simulator figures (`final_exponential.pdf`, `heavy_final_ratios.pdf`) plus three compact main tables (Tables 2–4), moved full numerical grids, diagnostics, and audit tables into Appendices A–D, and embedded the tested parameter grid (`T`, `K`, `μ`) directly beneath Figure 1.
- **Verification & changes made:** Checked that all moved numbers matched the underlying `results/full/final_reviewed/` and `calibration_convergence/` CSVs via `tests/validate_report_layout.py` and `tests/validate_final_artifacts.py`, while preserving my manually edited Sections 1–4.

---

## 5. Designing and Building the Multicore C++20 Prototype

- **Tool & reference:** Gemini/Antigravity (`gemini.md`, Conversation 3, Prompts 1–2, Dec 9) and Codex (`codex.md`, Conversation 2, Prompts 71, 75, Dec 9–10, 2026)
- **Key prompt:**
  > Can you analyze my report? It seems a little weak. Are there any CS systems or schedulers that i could improve with my queue theory results?
  >
  > please create a new work tree called `dispatchers` and implement number 1
- **Summary of LLM result:** Identified microsecond-scale FIFO RPC dispatchers (motivated by Shinjuku and Perséphone) as a direct systems setting for the simulator's completion-only blindness finding, and scaffolded a 7-core C++20 shared-memory prototype (`dispatchers/`) testing mid-request work-overrun checks (`work_overrun`) alongside periodic, age-corrected, and MSR-ET policies.
- **Verification & changes made:** Inspected the C++ implementation and raw per-seed benchmark outputs, compared it against a separate Ray experiment, and chose the multicore RPC dispatcher as the stronger, more directly controlled hardware testbed to replace an untested vLLM future-work section.

---

## 6. Five-Point Concurrency & Experimental Audit of the Prototype

- **Tool & reference:** Gemini/Antigravity (`gemini.md`, Conversation 3, Prompt 5, Dec 10) and Codex (`codex.md`, Conversation 2, Prompts 78–79, Dec 10, 2026)
- **Key prompt:**
  > What is your opinion on this critique?
  > - The mailbox has a C++ data race. The worker writes an ordinary `payload_` while the dispatcher can read it concurrently...
  > - The medians conceal important slow runs...
  > - "Fixes completion-trigger blindness" needs an ablation...
  > - Use narrower metric names...
  > - The timing windows are very short: approximately 0.1 seconds per run...
  >
  > Can you fix the two remaining issues, rerun the affected benchmarks, and replace the vLLM section with these prototype results
- **Summary of LLM result:** Confirmed all five issues in the first prototype: (1) a C++20 data race in the seqlock mailbox, (2) a single 4.2 ms OS-preemption outlier hidden by 5-seed medians that reversed mean p99 ordering under bounded noise, (3) confounding of routing metric vs. trigger when comparing `work_overrun` against count-based `completion_ack`, (4) overly broad throughput/message metric names, and (5) short ~0.1 s runs. Replaced the mailbox with a wait-free 3-slot triple buffer (`StatusMailbox`), added direct predicted-work ablations (`work_error_completion` and `work_completion_ack`), narrowed metrics to logical protocol operations and drain-inclusive throughput, and reran 329 hardware runs (~10x longer, 200k–300k requests across 7 paired seeds).
- **Verification & changes made:** Verified zero data races under ThreadSanitizer (`-fsanitize=thread`), ran all unit/concurrency tests (`make -C dispatchers test`), checked all 329 raw runs against all 47 summary rows via `tests/validate_report_layout.py`, and rewrote Section 8 (`docs/prototype_results.tex`) to report both means with 95% Student-$t$ intervals and medians honestly.

---

## 7. Final Structural, Reference, and Redundancy Review

- **Tool & reference:** Gemini/Antigravity (`gemini.md`, Conversation 2, Prompts 1–2, Dec 10) and Codex (`codex.md`, Conversation 2, Prompts 84–85, Dec 10, 2026)
- **Key prompt:**
  > Can you do a read over the final report? This is for a CS2242 graduate class in Probabilistic Algorithms. It should be 12-16 pages minus the appendix. Does it read well? Is the important information highlighted or buried in the appendicies? Anything redundant or hard to read?
  >
  > Can you fix this for me: Page 13 contains "Figure ??". Figure 3 floats onto a mostly empty page after the conclusion. Move it into the prototype discussion and enlarge its labels. Section 9 names Shinjuku and Perséphone without introducing or citing them; the bibliography still contains the unused vLLM references.
- **Summary of LLM result:** Caught an unresolved `Figure ??` label, Figure 3 floating past the conclusion, missing citations for Shinjuku and Perséphone, unused vLLM bibliography entries, and minor repetition across the abstract, introduction, and discussion. Updated the figure label, enlarged labels on `prototype_overrun.pdf`, added `\FloatBarrier` after Figure 3, and cleaned up the bibliography.
- **Verification & changes made:** Rebuilt `docs/report.pdf` via `scripts/build_report.py` (3-pass `pdflatex` with checks for unresolved references and overfull boxes), visually inspected every page of the rendered PDF, and manually finalized the wording of the abstract, discussion, conclusion, future work, and AI usage sections.
