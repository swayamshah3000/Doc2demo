# using namespace std
from pydantic import BaseModel, Field
from typing import List

class Feature(BaseModel):
    name: str = Field(description="The name of the feature.")
    description: str = Field(description="A short explanation of what the feature does.")
    business_value: str = Field(description="Why a company would want this (e.g., saves time, increases security).")

class DemoStep(BaseModel):
    step_number: int = Field(description="The sequential order of this step.")
    action: str = Field(description="The exact action the presenter should take (e.g., 'Click on Deploy').")
    narration: str = Field(description="The exact script the sales engineer should say out loud during this step.")

class DemoIntelligence(BaseModel):
    product_name: str
    target_users: List[str] = Field(description="List of user personas who benefit from this product.")
    features: List[Feature]
    demo_steps: List[DemoStep]