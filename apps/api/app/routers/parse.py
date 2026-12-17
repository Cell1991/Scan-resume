from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.schemas.scan import ParsedResume
from app.services.reading.file_validator import FileValidationError, validate_upload_bytes
from app.services.reading.pdf_parser import parse_resume_bytes

router = APIRouter()


@router.post("/parse", response_model=ParsedResume)
async def parse_resume(file: UploadFile = File(...)) -> ParsedResume:
    content = await file.read()
    try:
        validated = validate_upload_bytes(content=content, filename=file.filename)
    except FileValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    return await run_in_threadpool(
        parse_resume_bytes, content=validated.content, filename=validated.filename
    )
