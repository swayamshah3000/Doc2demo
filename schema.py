# using namespace std
from pydantic import BaseModel, Field
from typing import List


class Feature(BaseModel):
    name: str = Field(description="The name of the feature.")
    description: str = Field(description="A short explanation of what the feature does.")
    business_value: str = Field(description="Why a company would want this (e.g., saves time, increases security).")
    technical_value: str = Field(description="The technical mechanism behind the feature (e.g., what it syncs, how it works under the hood).")


class DemoStep(BaseModel):
    step: int = Field(description="The sequential order of this step.")
    title: str = Field(description="A short title for this step (e.g., 'Connect Git Repository').")
    action: str = Field(description="The exact action the presenter should take (e.g., 'Click on Deploy').")
    expected_result: str = Field(description="What the presenter should see happen after taking the action.")
    narration: str = Field(description="The exact script the sales engineer should say out loud during this step.")


class DemoIntelligence(BaseModel):
    product_name: str
    target_users: List[str] = Field(description="List of user personas who benefit from this product.")
    features: List[Feature]
    demo_steps: List[DemoStep]