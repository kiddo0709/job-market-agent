"""Pydantic models: the user's request, what the LLM must return, and the final brief."""

from typing import Literal, Optional

from pydantic import BaseModel, Field

Confidence = Literal["High", "Medium", "Low"]
Outlook = Literal["Favourable", "Competitive", "Hard to fill"]


class HiringRequest(BaseModel):
    role: str = ""
    location: str = ""
    seniority: Optional[str] = None
    work_mode: Optional[Literal["remote", "on-site", "hybrid"]] = None
    currency: Optional[str] = None


# ---- LLM outputs ----

class Interpretation(BaseModel):
    """How the model understood the request."""

    is_clear: bool = Field(description="False only if the role or location could mean materially different searches")
    questions: list[str] = Field(default_factory=list, description="1 to 3 targeted questions when not clear")
    role: str = Field(description="Best job title to search for")
    country_code: str = Field(description="Two-letter lowercase country code of the location, e.g. in, us, gb")
    where: str = Field(default="", description="City or state to search in; empty for the whole country")
    seniority: Optional[str] = None
    work_mode: Optional[Literal["remote", "on-site", "hybrid"]] = None
    assumptions: list[str] = Field(default_factory=list, description="Anything guessed that the user did not say")


class TitlePlan(BaseModel):
    """Job titles to search for."""

    title_variants: list[str] = Field(description="2 to 4 titles employers use for this same job")
    broader_titles: list[str] = Field(description="2 to 3 closely related titles, used only if results are scarce")


class PostingSkills(BaseModel):
    id: str
    skills: list[str] = Field(description="Skills, tools and qualifications named in this posting")


class BatchSkills(BaseModel):
    """Skills found in one batch of postings."""

    postings: list[PostingSkills]


class Narrative(BaseModel):
    """The written parts of the brief."""

    summary: str = Field(description="2 to 3 sentences on the market for this role and location")
    suggested_title: str = Field(description="Job title to use in the advert")


# ---- Final brief ----

class Insight(BaseModel):
    dimension: Literal["Demand", "Compensation", "Skills"]
    finding: str
    confidence: Confidence
    postings: int = Field(description="Number of postings behind this finding")


class SalaryBand(BaseModel):
    low: float = Field(description="25th percentile")
    median: float
    high: float = Field(description="75th percentile")
    currency: str
    period: str = "year"
    based_on: int


class Recommendations(BaseModel):
    job_title: str
    salary_band: Optional[SalaryBand] = None
    top_skills: list[str]


class HiringOutlook(BaseModel):
    rating: Outlook
    reason: str


class QuestionAnswer(BaseModel):
    question: str
    answer: str


class RunNotes(BaseModel):
    questions_and_answers: list[QuestionAnswer]
    postings_fetched: int
    postings_analysed: int
    search_retries: int
    search_plan: dict
    assumptions: list[str]
    errors: list[str]


class MarketBrief(BaseModel):
    role: str
    location: str
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    run_notes: RunNotes
    data_source: str = "The Adzuna API (http://www.adzuna.co.uk/)"
