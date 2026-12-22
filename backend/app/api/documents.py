"""Document upload, listing, retrieval, deletion, and re-ingestion routes."""

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

router = APIRouter()


class CategoryRequest(BaseModel):
    category: str = Field(default="General", max_length=40)


@router.post("/upload")
async def upload_document(request: Request, file: UploadFile = File(...), category: str = Form("General")):
    filename = file.filename or "uploaded-document"
    content = await file.read()
    record = request.app.state.services.indexer.ingest_bytes(filename, content, category)
    if record["ingestion_status"] == "failed":
        status_code = 400 if "traversal" in (record.get("error") or "").lower() or "invalid filename" in (record.get("error") or "").lower() else 422
        raise HTTPException(status_code=status_code, detail={"message": record["error"] or "Document ingestion failed", "error": record["error"]})
    return {"document": record, "chunk_count": record["chunk_count"], "duplicate": record.get("duplicate", False)}


@router.get("")
async def list_documents(request: Request):
    services = request.app.state.services
    documents = services.indexer.list_documents()
    return {
        "documents": documents,
        "successful": sum(1 for item in documents if item.get("ingestion_status") == "indexed"),
        "failed": sum(1 for item in documents if item.get("ingestion_status") == "failed"),
        "chunks": len(services.indexer.get_all_chunks()),
    }


@router.get("/{document_id}")
async def get_document(request: Request, document_id: str):
    record = request.app.state.services.indexer.get_document(document_id)
    if not record:
        raise HTTPException(status_code=404, detail="Document not found")
    return record


@router.patch("/{document_id}/category")
async def update_category(request: Request, document_id: str, payload: CategoryRequest):
    indexer = request.app.state.services.indexer
    record = indexer.get_document(document_id)
    if not record:
        raise HTTPException(status_code=404, detail="Document not found")
    record["category"] = payload.category.strip() or "General"
    indexer.registry[document_id] = record
    indexer._save_registry()
    return record


@router.get("/{document_id}/download")
async def download_document(request: Request, document_id: str):
    indexer = request.app.state.services.indexer
    record = indexer.get_document(document_id)
    if not record:
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        source_path = indexer.get_raw_path(record)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid source file path") from exc
    if not source_path.exists():
        raise HTTPException(status_code=404, detail="Source file is unavailable")
    return FileResponse(source_path, filename=record["source_filename"])


@router.post("/load-demo")
async def load_demo(request: Request):
    indexer = request.app.state.services.indexer
    demo_categories = {
        "hr_leave_policy.txt": "HR",
        "employee_benefits.txt": "HR",
        "it_security.txt": "IT",
        "technical_support.txt": "Technical",
        "operational_guidelines.txt": "Operations",
    }
    results = []
    for source in sorted(request.app.state.settings.data_raw.glob("*")):
        if source.name not in demo_categories:
            continue
        record = indexer.ingest_bytes(source.name, source.read_bytes(), demo_categories[source.name])
        results.append(record)
    return {
        "loaded": sum(1 for item in results if item.get("ingestion_status") == "indexed" and not item.get("duplicate")),
        "duplicates": sum(1 for item in results if item.get("duplicate")),
        "documents": results,
    }


@router.delete("/{document_id}")
async def delete_document(request: Request, document_id: str):
    deleted = request.app.state.services.indexer.delete_document(document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"deleted": True, "document_id": document_id}


@router.post("/{document_id}/reindex")
async def reindex_document(request: Request, document_id: str):
    record = request.app.state.services.indexer.reingest_document(document_id)
    if record.get("error"):
        raise HTTPException(status_code=422, detail=record["error"])
    return record
