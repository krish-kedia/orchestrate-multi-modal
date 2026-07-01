import csv
import os
import sys
import importlib.util
from dotenv import load_dotenv
from evidence_reviewer import MODEL_NAME

# Add parent src/ directory to path so batch_processor and its deps can be imported
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)

main_path = os.path.join(parent_dir, "batch_processor.py")
spec = importlib.util.spec_from_file_location("batch_processor", main_path)
batch_processor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(batch_processor)

process_claims = batch_processor.process_claims

# Resolve report path relative to this file so it works regardless of cwd
_REPORT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evaluation_report.md")


def evaluate():
    print("Running evaluation on sample_claims.csv...")
    process_claims(
        input_csv="data/dataset/sample_claims.csv",
        output_csv="data/evaluation_output.csv",
        user_history_csv="data/dataset/user_history.csv",
        evidence_req_csv="data/dataset/evidence_requirements.csv"
    )

    with open("data/dataset/sample_claims.csv", "r", encoding="utf-8") as f:
        expected = list(csv.DictReader(f))
    with open("data/evaluation_output.csv", "r", encoding="utf-8") as f:
        predicted = list(csv.DictReader(f))

    correct_status = 0
    correct_issue = 0
    correct_part = 0

    for i, row in enumerate(expected):
        p_row = predicted[i]
        if row["claim_status"] == p_row["claim_status"]:
            correct_status += 1
        if row["issue_type"] == p_row["issue_type"]:
            correct_issue += 1
        if row["object_part"] == p_row["object_part"]:
            correct_part += 1

    total = len(expected)
    report = f"""# Evaluation Report

- **Total Claims Processed**: {total}
- **Claim Status Accuracy**: {correct_status}/{total} ({correct_status/total*100:.1f}%)
- **Issue Type Accuracy**: {correct_issue}/{total} ({correct_issue/total*100:.1f}%)
- **Object Part Accuracy**: {correct_part}/{total} ({correct_part/total*100:.1f}%)

## Operational Analysis
- **Model Used**: {MODEL_NAME} via `google-genai` SDK
- **Rate Limit Handling**: Exponential backoff using `tenacity`
- **Output Validation**: Strict JSON schema using `pydantic`
"""
    with open(_REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(report)

    print(report)
    print(f"Report saved to: {_REPORT_PATH}")


if __name__ == "__main__":
    load_dotenv()
    evaluate()
