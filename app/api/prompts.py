from typing import List

from fastapi import APIRouter, HTTPException

from app.models.schemas import PromptCreate, PromptResponse, PromptUpdate
from app.services import prompt_service

router = APIRouter()


@router.get("/", response_model=List[dict])
def list_prompts():
    return prompt_service.list_prompts()


@router.get("/{name}", response_model=dict)
def get_prompt(name: str):
    p = prompt_service.get_prompt_detail(name)
    if not p:
        raise HTTPException(404, "Prompt not found")
    return p


@router.put("/{name}", response_model=dict)
def upsert_prompt(name: str, body: PromptUpdate):
    prompt_service.save_prompt(
        name=name,
        description=body.description or "",
        system_prompt=body.system_prompt or "",
        user_prompt_template=body.user_prompt_template or "",
    )
    return prompt_service.get_prompt_detail(name)


@router.delete("/{name}")
def delete_prompt(name: str):
    if prompt_service.delete_prompt(name):
        return {"ok": True}
    raise HTTPException(404, "Prompt not found")
