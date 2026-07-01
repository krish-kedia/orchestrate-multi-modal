# Multi-Modal Evidence Review System

An automated AI pipeline that verifies visual damage claims for physical objects by cross-referencing user-submitted images, claim transcripts, and historical user data using a Vision-Language Model.

---

## 📌 The Problem

Insurance and e-commerce platforms handle thousands of damage claims daily — for cars, laptops, and packages. Manually reviewing each claim's photos is time-consuming and subjective.

This system automates that review process: given a user's damage claim transcript and one or more photos, it uses Gemini 3.1 Flash Lite to visually inspect the images and determine whether the evidence **supports**, **contradicts**, or is **insufficient** to evaluate the claim. It also identifies the issue type, affected part, severity, and any fraud or quality risk flags.

---

## 🚀 What We Have Built

A robust, production-style batch inference pipeline capable of:

1. **Multi-Modal Data Processing** — Reads batch inputs from CSVs containing textual claim transcripts and paths to one or more submitted images per claim.
2. **Chain-of-Thought Visual Reasoning** — Forces the LLM to articulate step-by-step visual observations before committing to a final verdict, improving accuracy on ambiguous cases.
3. **Structured Extraction** — Enforces strictly typed output schemas using `pydantic` (enums for issue type, object part, severity, and risk flags), ensuring downstream-safe CSV output.
4. **Image Preprocessing** — Uses `Pillow` to resize images to a maximum of 1024×1024 and compress them before sending to the API, reducing latency and payload size.
5. **Resilient Concurrent Execution** — Processes claims in parallel using `ThreadPoolExecutor` with thread-safe CSV writes. Optimized for the **Gemini Free Tier** (2 workers, 15 RPM). Increase `max_workers` in `src/batch_processor.py` for paid tier speedups.

A sample output is available at [`data/predictions.csv`](./data/predictions.csv) for reference.

---

## 🛠️ Tech Stack & Reasoning

| Library | Purpose |
|---|---|
| **Python 3** | Core orchestration logic |
| **`google-genai` (Gemini 3.1 Flash Lite)** | Vision-Language Model — chosen for its cost-efficiency, speed, and multi-modal reasoning with structured output support |
| **`pydantic`** | Enforces a strict JSON schema on LLM output, guaranteeing all enum fields are valid before writing to CSV |
| **`Pillow`** | Resizes and compresses images in-memory before upload to reduce API payload size and latency |
| **`python-dotenv`** | Loads `GEMINI_API_KEY` from a `.env` file, keeping secrets out of source code |
| **`tenacity`** | Exponential backoff retry on API failures (rate limits, transient errors) |
| **`tqdm`** | Progress bars for batch processing visibility |

---

## 🏗️ Architecture

### Main Prediction Pipeline

```mermaid
flowchart TD
    A[data/dataset/claims.csv] --> B
    A2[data/dataset/user_history.csv] --> B
    A3[data/dataset/evidence_requirements.csv] --> B
    B("batch_processor.py — ThreadPoolExecutor") --> C

    subgraph EvidenceReviewer ["evidence_reviewer.py — per claim"]
        C[Build Prompt: Claim + History + Requirements] --> D[Pillow: Resize and Compress Images]
        D --> E["Gemini 3.1 Flash Lite API — temp=0, structured output"]
        E --> F[Chain-of-Thought Reasoning]
        F --> G[Pydantic Schema Validation: ReviewResult]
    end

    G --> H[Thread-safe CSV Write]
    H --> I[data/predictions.csv]
```

### Evaluation Pipeline

```mermaid
flowchart TD
    J["data/dataset/sample_claims.csv — Labeled ground truth"] --> K(evaluator.py)
    K --> L["Runs batch_processor on sample set — Gemini 3.1 Flash Lite"]
    L --> M[data/evaluation_output.csv]
    M --> N["Compare predicted vs expected: claim_status, issue_type, object_part"]
    N --> O[src/evaluation/evaluation_report.md: Accuracy Report]
```

---

## 📁 Project Structure

```
.
├── src/                         # All source code
│   ├── evidence_reviewer.py     # Core agent: builds prompt, calls Gemini, validates output
│   ├── batch_processor.py       # Batch runner: reads CSV, dispatches concurrent jobs, writes output
│   ├── data_models.py           # Pydantic schemas and enums for structured LLM output
│   └── evaluation/
│       ├── evaluator.py         # Runs pipeline on labeled sample and computes accuracy metrics
│       └── evaluation_report.md # Auto-generated accuracy report (git-ignored)
│
├── data/
│   ├── dataset/
│   │   ├── claims.csv           # Input claims to run predictions on
│   │   ├── sample_claims.csv    # Labeled claims for evaluation (includes expected output)
│   │   ├── user_history.csv     # Historical claim data per user (risk context)
│   │   ├── evidence_requirements.csv  # Min. image evidence rules per object/issue type
│   │   └── images/              # Submitted claim images (test/ and sample/)
│   └── predictions.csv          # Sample output — predictions generated for claims.csv
│
├── .env.example                 # Template for required environment variables
├── .gitignore
├── requirements.txt
└── README.md
```

---

## 📊 Sample Output

The file [`data/predictions.csv`](./data/predictions.csv) contains predictions generated by this pipeline. Each row corresponds to one claim and includes:

| Column | Description |
|---|---|
| `evidence_standard_met` | `true`/`false` — whether submitted images meet the minimum evidence bar |
| `evidence_standard_met_reason` | Short explanation for the evidence decision |
| `risk_flags` | Semicolon-separated flags (e.g., `blurry_image;wrong_angle`) |
| `issue_type` | Detected issue (e.g., `dent`, `crack`, `torn_packaging`) |
| `object_part` | Affected part (e.g., `front_bumper`, `screen`, `box`) |
| `claim_status` | Final verdict: `supported`, `contradicted`, or `not_enough_information` |
| `claim_status_justification` | Image-grounded explanation of the verdict |
| `supporting_image_ids` | Image IDs that support the decision |
| `valid_image` | `true`/`false` — whether images are usable for automated review |
| `severity` | `none`, `low`, `medium`, `high`, or `unknown` |

---

## ⚙️ Setup & Usage

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure your API key
Copy `.env.example` to `.env` and fill in your Gemini API key:
```bash
cp .env.example .env
```
```env
GEMINI_API_KEY=your_gemini_api_key_here
```
> Get your free API key at [Google AI Studio](https://aistudio.google.com/app/apikey).

### 3. Run evaluation (sample claims with known ground truth)
```bash
python src/evaluation/evaluator.py
```
This produces `data/evaluation_output.csv` and prints an accuracy report.

### 4. Run predictions on the full dataset
```bash
python src/batch_processor.py
```
Output is written to `data/predictions.csv`.

### ⚡ Scaling up (paid API tier)
The number of concurrent workers can be tuned via the `--workers` flag without editing source code:
```bash
# Paid tier example — 10 parallel workers for much faster throughput
python src/batch_processor.py --workers 10
```
Free tier default is `--workers 2` (safe for 15 RPM limit). Gemini 3.1 Flash Lite is the most cost-efficient model in the Gemini 3 series — ideal for high-volume batch inference.