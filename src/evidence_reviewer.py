import os
import io
from dotenv import load_dotenv
from PIL import Image
from google import genai
from google.genai import types
from data_models import ReviewResult
from tenacity import retry, wait_exponential, stop_after_attempt

# Model used for all inference — update here to change across the entire pipeline
MODEL_NAME = "gemini-3.1-flash-lite"


class EvidenceReviewer:
    def __init__(self):
        # Load .env so this class works correctly when imported directly
        load_dotenv()
        self.api_key = os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY environment variable is not set. "
                "Please create a .env file or set it in your environment."
            )
        self.client = genai.Client(api_key=self.api_key)
        self.model_name = MODEL_NAME

    @retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(3))
    def _call_gemini(self, contents: list) -> ReviewResult:
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=contents,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ReviewResult,
                temperature=0.0
            ),
        )
        return ReviewResult.model_validate_json(response.text)

    def review_claim(self, user_claim: str, claim_object: str, image_paths: list[str],
                     user_history_summary: str, evidence_requirements: str) -> dict:

        prompt = f"""You are an expert claims reviewer verifying visual evidence for damage claims.
Your goal is to decide whether the submitted images support the claim, contradict it, or do not provide enough information.

Guidelines:
- Images are the primary source of truth.
- Use history to add risk context through `risk_flags` and justifications, but it should not override clear visual evidence by itself.
- Provide clear justifications grounded in the image.

Evidence Requirements:
{evidence_requirements}

User History Summary:
{user_history_summary}

Claim Object: {claim_object}
User Claim Transcript:
{user_claim}

Output exactly matching the JSON schema provided.
If there are multiple images, the provided images match the order they are listed in the user's submission. Extract the filename without extension as the image ID (e.g. img_1).
"""
        contents = [prompt]

        for img_path in image_paths:
            try:
                img = Image.open(img_path)
                # Convert RGBA/palette modes to RGB before saving as JPEG
                if img.mode in ("RGBA", "P"):
                    img = img.convert("RGB")
                img.thumbnail((1024, 1024))
                byte_stream = io.BytesIO()
                img.save(byte_stream, format="JPEG", quality=85)
                contents.append(
                    types.Part.from_bytes(data=byte_stream.getvalue(), mime_type="image/jpeg")
                )
            except Exception as e:
                print(f"Warning: Failed to load image {img_path}: {e}")

        try:
            result = self._call_gemini(contents)

            # Collapse risk flag list to semicolon-separated string; use "none" if empty or only "none"
            risk_flags_list = [f.value for f in result.risk_flags if f.value != "none"]
            risk_flags_val = ";".join(risk_flags_list) if risk_flags_list else "none"

            # Collapse supporting image IDs list; use "none" if empty
            supporting_ids_list = [sid for sid in result.supporting_image_ids if sid.lower() != "none"]
            supporting_ids_val = ";".join(supporting_ids_list) if supporting_ids_list else "none"

            return {
                "evidence_standard_met": str(result.evidence_standard_met).lower(),
                "evidence_standard_met_reason": result.evidence_standard_met_reason,
                "risk_flags": risk_flags_val,
                "issue_type": result.issue_type.value,
                "object_part": result.object_part.value,
                "claim_status": result.claim_status.value,
                "claim_status_justification": result.claim_status_justification,
                "supporting_image_ids": supporting_ids_val,
                "valid_image": str(result.valid_image).lower(),
                "severity": result.severity.value,
            }
        except Exception as e:
            print(f"Error during VLM call: {e}")
            # Return a clearly marked fallback row so failures are visible in the output
            return {
                "evidence_standard_met": "false",
                "evidence_standard_met_reason": f"Pipeline error: {e}",
                "risk_flags": "manual_review_required",
                "issue_type": "unknown",
                "object_part": "unknown",
                "claim_status": "not_enough_information",
                "claim_status_justification": f"Automated review failed: {e}",
                "supporting_image_ids": "none",
                "valid_image": "false",
                "severity": "unknown",
            }
