from fastapi import APIRouter, File, HTTPException, UploadFile

from app.schemas.scan import ParsedResume
from app.services.pdf_parser import parse_resume_bytes

router = APIRouter()


@router.post("/parse", response_model=ParsedResume)
async def parse_resume(file: UploadFile = File(...)) -> ParsedResume:
    filename = (file.filename or "").lower()
    if not filename.endswith((".pdf", ".docx")):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Please upload a PDF or DOCX file.",
        )

    content = await file.read()
    return parse_resume_bytes(content=content, filename=filename)
