from enum import Enum
from pydantic import BaseModel, Field
from typing import List

class ClaimStatus(str, Enum):
    supported = "supported"
    contradicted = "contradicted"
    not_enough_information = "not_enough_information"

class IssueType(str, Enum):
    dent = "dent"
    scratch = "scratch"
    crack = "crack"
    glass_shatter = "glass_shatter"
    broken_part = "broken_part"
    missing_part = "missing_part"
    torn_packaging = "torn_packaging"
    crushed_packaging = "crushed_packaging"
    water_damage = "water_damage"
    stain = "stain"
    none = "none"
    unknown = "unknown"

class ObjectPart(str, Enum):
    # --- Car parts ---
    front_bumper = "front_bumper"
    rear_bumper = "rear_bumper"
    door = "door"
    hood = "hood"
    windshield = "windshield"
    side_mirror = "side_mirror"
    headlight = "headlight"
    taillight = "taillight"
    fender = "fender"
    quarter_panel = "quarter_panel"
    # --- Laptop parts ---
    screen = "screen"
    keyboard = "keyboard"
    trackpad = "trackpad"
    hinge = "hinge"
    lid = "lid"
    corner = "corner"
    port = "port"
    base = "base"
    body = "body"
    # --- Package parts ---
    box = "box"
    package_corner = "package_corner"
    package_side = "package_side"
    seal = "seal"
    label = "label"
    contents = "contents"
    item = "item"
    # --- Fallback ---
    unknown = "unknown"

class RiskFlag(str, Enum):
    none = "none"
    blurry_image = "blurry_image"
    cropped_or_obstructed = "cropped_or_obstructed"
    low_light_or_glare = "low_light_or_glare"
    wrong_angle = "wrong_angle"
    wrong_object = "wrong_object"
    wrong_object_part = "wrong_object_part"
    damage_not_visible = "damage_not_visible"
    claim_mismatch = "claim_mismatch"
    possible_manipulation = "possible_manipulation"
    non_original_image = "non_original_image"
    text_instruction_present = "text_instruction_present"
    user_history_risk = "user_history_risk"
    manual_review_required = "manual_review_required"

class Severity(str, Enum):
    none = "none"
    low = "low"
    medium = "medium"
    high = "high"
    unknown = "unknown"

class ReviewResult(BaseModel):
    reasoning_process: str = Field(description="Step-by-step visual observations and reasoning before making the final decision.")
    evidence_standard_met: bool = Field(description="true if the image set is sufficient to evaluate the claim; otherwise false")
    evidence_standard_met_reason: str = Field(description="short reason for the evidence decision")
    risk_flags: List[RiskFlag] = Field(description="List of risk flags. Use ['none'] if none apply.")
    issue_type: IssueType = Field(description="visible issue type")
    object_part: ObjectPart = Field(description="relevant object part")
    claim_status: ClaimStatus = Field(description="final decision: supported, contradicted, or not_enough_information")
    claim_status_justification: str = Field(description="concise image-grounded explanation; mention relevant image IDs when helpful")
    supporting_image_ids: List[str] = Field(description="image IDs supporting the decision. Use ['none'] if no image is sufficient")
    valid_image: bool = Field(description="true if the image set is usable for automated review; otherwise false")
    severity: Severity = Field(description="severity of the issue")
