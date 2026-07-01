import csv
import os
import argparse
import concurrent.futures
import threading
from evidence_reviewer import EvidenceReviewer
from tqdm import tqdm


def load_csv_to_dict(filepath, key_column):
    data = {}
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            data[row[key_column]] = row
    return data


def process_claims(input_csv, output_csv, user_history_csv, evidence_req_csv, max_workers=2):
    user_history = load_csv_to_dict(user_history_csv, "user_id")

    evidence_req = []
    with open(evidence_req_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            evidence_req.append(row)

    def get_evidence_requirements(claim_object):
        reqs = []
        for r in evidence_req:
            if r["claim_object"] in ["all", claim_object]:
                reqs.append(f"- {r['applies_to']}: {r['minimum_image_evidence']}")
        return "\n".join(reqs)

    output_headers = [
        "user_id", "image_paths", "user_claim", "claim_object",
        "evidence_standard_met", "evidence_standard_met_reason",
        "risk_flags", "issue_type", "object_part", "claim_status",
        "claim_status_justification", "supporting_image_ids",
        "valid_image", "severity"
    ]

    reviewer = EvidenceReviewer()
    failed_rows = []

    with open(input_csv, "r", encoding="utf-8") as f_in, \
         open(output_csv, "w", encoding="utf-8", newline="") as f_out:

        reader = csv.DictReader(f_in)
        writer = csv.DictWriter(f_out, fieldnames=output_headers)
        writer.writeheader()

        rows = list(reader)
        write_lock = threading.Lock()

        def process_row(row):
            uid = row["user_id"]
            user_claim = row["user_claim"]
            claim_object = row["claim_object"]
            image_paths = row["image_paths"].split(";")

            u_history = user_history.get(uid, {})
            history_summary = u_history.get("history_summary", "No history available.")

            ev_req_str = get_evidence_requirements(claim_object)

            full_image_paths = []
            for path in image_paths:
                if path.startswith("dataset/"):
                    full_image_paths.append(os.path.join("data", path))
                else:
                    full_image_paths.append(os.path.join("data", "dataset", path))

            result = reviewer.review_claim(
                user_claim=user_claim,
                claim_object=claim_object,
                image_paths=full_image_paths,
                user_history_summary=history_summary,
                evidence_requirements=ev_req_str
            )

            output_row = {
                "user_id": uid,
                "image_paths": row["image_paths"],
                "user_claim": user_claim,
                "claim_object": claim_object,
            }
            output_row.update(result)

            # Track rows that hit the error fallback so we can report them at the end
            if "Pipeline error" in result.get("evidence_standard_met_reason", ""):
                failed_rows.append(uid)

            with write_lock:
                writer.writerow(output_row)

        # Note: max_workers defaults to 2, optimized for Gemini's free tier (15 RPM).
        # Pass --workers N on the command line to increase for paid API tiers.
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(process_row, row) for row in rows]
            for future in tqdm(
                concurrent.futures.as_completed(futures),
                total=len(rows),
                desc="Processing claims"
            ):
                future.result()

    if failed_rows:
        print(f"\n⚠️  {len(failed_rows)} claim(s) failed and were written with error fallbacks:")
        for uid in failed_rows:
            print(f"   - user_id: {uid}")
    else:
        print(f"\n✅ All {len(rows)} claims processed successfully.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the Evidence Review pipeline on a claims CSV.")
    parser.add_argument("--input",    default="data/dataset/claims.csv",              help="Path to input claims CSV")
    parser.add_argument("--output",   default="data/predictions.csv",                 help="Path to write predictions CSV")
    parser.add_argument("--history",  default="data/dataset/user_history.csv",        help="Path to user history CSV")
    parser.add_argument("--evidence", default="data/dataset/evidence_requirements.csv", help="Path to evidence requirements CSV")
    parser.add_argument("--workers",  type=int, default=2,                            help="Concurrent workers (default: 2 for free tier)")
    args = parser.parse_args()

    process_claims(args.input, args.output, args.history, args.evidence, max_workers=args.workers)
