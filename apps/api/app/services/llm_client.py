from app.schemas.scan import ActionVerbSuggestion, CritiqueResult


async def generate_hr_critique(
    resume_text: str,
    job_description: str,
) -> CritiqueResult:
    """Stubbed LLM critique service. Wire Gemini/OpenAI structured output here."""
    _ = (resume_text, job_description)
    return CritiqueResult(
        weak_action_verbs=[
            ActionVerbSuggestion(
                original="Responsible for building APIs",
                suggestion="Architected and delivered RESTful APIs",
            )
        ],
        quantification_tips=[
            "Add measurable metrics (e.g. reduced latency by 35%, served 10k daily users)."
        ],
        hr_strengths=["Clear technical stack alignment with backend requirements."],
        hr_weaknesses=["Missing quantified business impact in recent experience bullets."],
    )
