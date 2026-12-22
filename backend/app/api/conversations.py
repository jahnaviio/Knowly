"""Conversation history and persistent preference endpoints."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field


router = APIRouter()


class CreateConversationRequest(BaseModel):
    title: str = Field(default="New conversation", max_length=120)


class RenameConversationRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class PreferencesRequest(BaseModel):
    preferences: dict[str, str | int | float | bool]


@router.get("")
async def list_conversations(request: Request):
    return {"conversations": request.app.state.persistence.list_conversations()}


@router.post("")
async def create_conversation(request: Request, payload: CreateConversationRequest):
    conversation = request.app.state.persistence.create_conversation(payload.title)
    return conversation


@router.get("/preferences/current")
async def get_preferences(request: Request):
    return {"preferences": request.app.state.persistence.get_preferences()}


@router.put("/preferences/current")
async def set_preferences(request: Request, payload: PreferencesRequest):
    preferences = request.app.state.persistence.set_preferences(payload.preferences)
    return {"preferences": preferences}


@router.get("/{conversation_id}")
async def get_conversation(request: Request, conversation_id: str):
    conversation = request.app.state.persistence.get_conversation(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@router.patch("/{conversation_id}")
async def rename_conversation(request: Request, conversation_id: str, payload: RenameConversationRequest):
    try:
        conversation = request.app.state.persistence.rename_conversation(conversation_id, payload.title)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@router.delete("/{conversation_id}")
async def delete_conversation(request: Request, conversation_id: str):
    deleted = request.app.state.persistence.delete_conversation(conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"deleted": True, "conversation_id": conversation_id}
