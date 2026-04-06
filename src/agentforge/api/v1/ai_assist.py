"""AI Assist API — autocomplete y chat para el editor Monaco.

Endpoints:
- POST /ai/complete — dado código + cursor, genera sugerencia de completado
- POST /ai/chat — chat inline sobre el código seleccionado (explain, refactor, fix, etc.)
- POST /ai/generate — genera código desde una descripción en lenguaje natural
"""

import logging

from fastapi import APIRouter
from pydantic import BaseModel

from agentforge.llm.router import llm_router

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["ai-assist"])


class CompleteRequest(BaseModel):
    code: str           # código antes del cursor
    suffix: str = ""    # código después del cursor
    language: str = "python"
    file_path: str = ""
    max_tokens: int = 256


class CompleteResponse(BaseModel):
    suggestion: str
    tokens_used: int = 0


class ChatRequest(BaseModel):
    code: str           # código seleccionado o archivo completo
    instruction: str    # "explain this", "refactor", "add types", "fix bug", etc.
    language: str = "python"
    file_path: str = ""


class ChatResponse(BaseModel):
    response: str
    code: str | None = None  # código generado si aplica
    tokens_used: int = 0


class GenerateRequest(BaseModel):
    description: str    # "Create a function that validates email"
    language: str = "python"
    context: str = ""   # código circundante para contexto


class GenerateResponse(BaseModel):
    code: str
    tokens_used: int = 0


@router.post("/complete", response_model=CompleteResponse)
async def ai_complete(req: CompleteRequest):
    """Autocomplete: genera la continuación del código en la posición del cursor."""
    prompt = f"""Complete the following {req.language} code. Only output the completion, nothing else.
Do not repeat the existing code. Continue naturally from where it ends.

```{req.language}
{req.code}```"""

    if req.suffix:
        prompt += f"\n\nCode after cursor:\n```{req.language}\n{req.suffix}```"

    sys_msg = (
        "You are a code completion engine. Output ONLY the code that should come next. "
        "No markdown, no explanations, no backticks."
    )
    messages = [{"role": "system", "content": sys_msg}, {"role": "user", "content": prompt}]

    response = await llm_router.completion(messages, max_tokens=req.max_tokens)
    suggestion = response.choices[0].message.content or ""
    tokens = response.usage.total_tokens if response.usage else 0

    # Limpiar: quitar backticks si los generó
    suggestion = suggestion.strip()
    if suggestion.startswith("```"):
        lines = suggestion.split("\n")
        suggestion = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])

    return CompleteResponse(suggestion=suggestion.strip(), tokens_used=tokens)


@router.post("/chat", response_model=ChatResponse)
async def ai_chat(req: ChatRequest):
    """Chat inline: pregunta o instrucción sobre un fragmento de código."""
    messages = [
        {"role": "system", "content": f"""You are an AI coding assistant integrated in a code editor.
The user is working on a {req.language} file{f' ({req.file_path})' if req.file_path else ''}.
Answer concisely. If the user asks to modify code, provide the modified code in a code block.
If explaining, be brief and clear."""},
        {"role": "user", "content": f"""Code:
```{req.language}
{req.code}
```

Instruction: {req.instruction}"""},
    ]

    response = await llm_router.completion(messages)
    content = response.choices[0].message.content or ""
    tokens = response.usage.total_tokens if response.usage else 0

    # Extraer código si hay un code block en la respuesta
    generated_code = None
    if "```" in content:
        import re
        match = re.search(r"```(?:\w+)?\n([\s\S]*?)```", content)
        if match:
            generated_code = match.group(1).strip()

    return ChatResponse(response=content, code=generated_code, tokens_used=tokens)


@router.post("/generate", response_model=GenerateResponse)
async def ai_generate(req: GenerateRequest):
    """Genera código desde una descripción en lenguaje natural."""
    context_hint = ""
    if req.context:
        context_hint = f"\n\nExisting code in the file for context:\n```{req.language}\n{req.context}\n```"

    gen_sys = "You are a code generator. Output ONLY the code, no explanations. Use best practices."
    messages = [
        {"role": "system", "content": gen_sys},
        {"role": "user", "content": f"Generate {req.language} code: {req.description}{context_hint}"},
    ]

    response = await llm_router.completion(messages)
    content = response.choices[0].message.content or ""
    tokens = response.usage.total_tokens if response.usage else 0

    # Limpiar backticks
    code = content.strip()
    if code.startswith("```"):
        lines = code.split("\n")
        code = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])

    return GenerateResponse(code=code.strip(), tokens_used=tokens)
