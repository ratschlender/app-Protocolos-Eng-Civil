"""Engenheiro de Campo IA - Backend
Construction Site AI Copilot for Brazilian jobsites.
"""
from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import uuid
import base64
import tempfile
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Any
from pydantic import BaseModel, Field, EmailStr
import asyncio

import jwt

try:
    from emergentintegrations.llm.chat import LlmChat, UserMessage, FileContent
    from emergentintegrations.llm.openai.speech_to_text import OpenAISpeechToText
except Exception as exc:
    class UserMessage:
        def __init__(self, text: str, file_contents=None):
            self.text = text
            self.file_contents = file_contents or []

    class FileContent:
        def __init__(self, content_type: str, file_content_base64: str):
            self.content_type = content_type
            self.file_content_base64 = file_content_base64

    class LlmChat:
        def __init__(self, *args, **kwargs):
            self._error = exc

        def with_model(self, *args, **kwargs):
            return self

        async def send_message(self, *args, **kwargs):
            raise RuntimeError(f"emergentintegrations não disponível: {self._error}")

    class OpenAISpeechToText:
        def __init__(self, *args, **kwargs):
            self._error = exc

        def transcribe(self, *args, **kwargs):
            raise RuntimeError(f"emergentintegrations não disponível: {self._error}")


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# --- Env ---
MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'test_database')
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY', 'demo-key')
JWT_SECRET = os.environ.get('JWT_SECRET', 'local-demo-secret')
JWT_ALG = "HS256"
JWT_EXP_HOURS = 24 * 30

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

app = FastAPI(title="Engenheiro de Campo IA")
api_router = APIRouter(prefix="/api")
security = HTTPBearer(auto_error=False)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

DEMO_DATA_PATH = ROOT_DIR / "demo_data.json"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


def verify_pw(pw: str, h: str) -> bool:
    try:
        return hash_pw(pw) == h
    except Exception:
        return False


def load_demo_store() -> dict[str, Any]:
    if DEMO_DATA_PATH.exists():
        try:
            data = json.loads(DEMO_DATA_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for user in data.get("users", []):
                    if isinstance(user, dict) and user.get("email") and ("@demo.com" in user.get("email", "") or user.get("role") in {"engenheiro", "estagiario", "mestre_obras", "tec_seguranca", "diretor"}):
                        user["password_hash"] = hash_pw("demo123")
                DEMO_DATA_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                return data
        except Exception:
            pass
    demo_store = {
        "obra": {
            "id": "obra-demo",
            "name": "Residencial Vila Nova",
            "address": "Modo demo local",
            "progress": 62,
            "start_date": "2025-08-01",
            "end_date": "2026-12-15",
            "seeded": True,
            "created_at": now_iso(),
        },
        "users": [
            {"id": "demo-engenheiro", "name": "Ana Silva", "email": "engenheiro@demo.com", "password_hash": hash_pw("demo123"), "role": "engenheiro", "obra_id": "obra-demo", "created_at": now_iso()},
            {"id": "demo-estagiario", "name": "Pedro Costa", "email": "estagiario@demo.com", "password_hash": hash_pw("demo123"), "role": "estagiario", "obra_id": "obra-demo", "created_at": now_iso()},
            {"id": "demo-mestre", "name": "Carlos Souza", "email": "mestre@demo.com", "password_hash": hash_pw("demo123"), "role": "mestre_obras", "obra_id": "obra-demo", "created_at": now_iso()},
            {"id": "demo-seguranca", "name": "Roberto Lima", "email": "seguranca@demo.com", "password_hash": hash_pw("demo123"), "role": "tec_seguranca", "obra_id": "obra-demo", "created_at": now_iso()},
            {"id": "demo-diretor", "name": "Marcia Oliveira", "email": "diretor@demo.com", "password_hash": hash_pw("demo123"), "role": "diretor", "obra_id": "obra-demo", "created_at": now_iso()},
        ],
        "nonconformities": [
            {"id": "nc-demo-1", "obra_id": "obra-demo", "user_id": "seed", "user_name": "Sistema", "title": "Falta de guarda-corpo no pavimento 5", "description": "Ausência de proteção coletiva na periferia da laje.", "severity": "critica", "status": "aberta", "auto_generated": False, "created_at": now_iso()},
        ],
        "rdos": [
            {"id": "rdo-demo-1", "obra_id": "obra-demo", "user_id": "seed", "user_name": "Sistema", "text": "Concretagem dos pilares P1 a P8. Equipe de 14 trabalhadores. Clima ensolarado. Sem incidentes.", "weather": "ensolarado", "workers_count": 14, "date": "2026-05-14", "created_at": now_iso()},
        ],
        "checklists": [
            {"id": "check-demo-1", "obra_id": "obra-demo", "user_id": "seed", "user_name": "Sistema", "service_type": "alvenaria", "items": [{"id": "item-demo-1", "title": "Prumo", "status": "ok", "note": "Conforme"}, {"id": "item-demo-2", "title": "Nível", "status": "pendente", "note": ""}], "status": "em_andamento", "created_at": now_iso()},
        ],
        "inspections": [
            {"id": "insp-demo-1", "obra_id": "obra-demo", "user_id": "seed", "user_name": "Sistema", "image_base64": "", "location": "Pavimento 2", "analysis": {"issues": [], "summary": "Análise demo local"}, "created_at": now_iso()},
        ],
        "photos": [],
        "epis": [],
        "quality": [],
        "chat_messages": [],
    }
    DEMO_DATA_PATH.write_text(json.dumps(demo_store, ensure_ascii=False, indent=2), encoding="utf-8")
    return demo_store


def save_demo_store() -> None:
    DEMO_DATA_PATH.write_text(json.dumps(demo_store, ensure_ascii=False, indent=2), encoding="utf-8")


demo_store = load_demo_store()


# ====================== HELPERS ======================
def uid() -> str:
    return str(uuid.uuid4())

def clean_doc(doc: dict) -> dict:
    if not doc:
        return doc
    doc.pop("_id", None)
    return doc

def make_token(user_id: str) -> str:
    payload = {"sub": user_id, "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXP_HOURS)}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)

async def use_demo_mode() -> bool:
    if db is None:
        return True
    try:
        await asyncio.wait_for(db.command("ping"), timeout=0.5)
        return False
    except (asyncio.TimeoutError, Exception):
        return True


def find_demo_user(email: str) -> Optional[dict]:
    for user in demo_store.get("users", []):
        if user.get("email") == email.lower():
            return user
    return None


def sanitize_user(user: dict) -> dict:
    cleaned = dict(user)
    cleaned.pop("password_hash", None)
    cleaned.pop("_id", None)
    return cleaned


async def get_current_user(creds: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    if not creds:
        raise HTTPException(401, "Não autenticado")
    try:
        payload = jwt.decode(creds.credentials, JWT_SECRET, algorithms=[JWT_ALG])
    except Exception:
        raise HTTPException(401, "Token inválido")
    if await use_demo_mode():
        user = next((u for u in demo_store.get("users", []) if u.get("id") == payload["sub"]), None)
        if not user:
            raise HTTPException(401, "Usuário não encontrado")
        return sanitize_user(user)
    try:
        user = await db.users.find_one({"id": payload["sub"]}, {"_id": 0, "password_hash": 0})
    except Exception:
        raise HTTPException(401, "Token inválido")
    if not user:
        raise HTTPException(401, "Usuário não encontrado")
    return user


# ====================== MODELS ======================
ROLES = ["estagiario", "engenheiro", "mestre_obras", "tec_seguranca", "diretor"]

class RegisterReq(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str = "engenheiro"

class LoginReq(BaseModel):
    email: EmailStr
    password: str

class ChatReq(BaseModel):
    session_id: str
    message: str

class RDOCreate(BaseModel):
    obra_id: str
    text: str
    voice_transcript: Optional[str] = None
    weather: Optional[str] = None
    workers_count: Optional[int] = None

class PhotoCreate(BaseModel):
    obra_id: str
    image_base64: str  # data URL or raw base64
    note: Optional[str] = None

class InspectionCreate(BaseModel):
    obra_id: str
    image_base64: str
    location: Optional[str] = None

class ChecklistGenReq(BaseModel):
    service_type: str  # alvenaria, concretagem, impermeabilizacao, etc
    obra_id: str

class ChecklistItemUpdate(BaseModel):
    item_id: str
    status: str  # ok, nok, na
    note: Optional[str] = None

class NCCreate(BaseModel):
    obra_id: str
    title: str
    description: str
    severity: str = "media"  # baixa, media, alta, critica
    location: Optional[str] = None
    photo_id: Optional[str] = None

class EPICreate(BaseModel):
    obra_id: str
    worker_name: str
    worker_company: str
    worker_role: str
    epi_type: str
    delivery_date: str
    expiry_days: int = 180
    signature_base64: Optional[str] = None

class QualityCreate(BaseModel):
    obra_id: str
    type: str  # FVS, FVM
    service: str
    location: str
    result: str  # aprovado, reprovado, pendente
    notes: Optional[str] = None


# ====================== AUTH ======================
@api_router.post("/auth/register")
async def register(req: RegisterReq):
    if req.role not in ROLES:
        raise HTTPException(400, f"Cargo inválido. Use: {ROLES}")
    if await use_demo_mode():
        existing = find_demo_user(req.email.lower())
        if existing:
            raise HTTPException(400, "E-mail já cadastrado")
        user_id = uid()
        user = {"id": user_id, "name": req.name, "email": req.email.lower(), "password_hash": hash_pw(req.password), "role": req.role, "obra_id": demo_store.get("obra", {}).get("id"), "created_at": now_iso()}
        demo_store.setdefault("users", []).append(user)
        save_demo_store()
        return {"token": make_token(user_id), "user": sanitize_user(user)}

    existing = await db.users.find_one({"email": req.email.lower()})
    if existing:
        raise HTTPException(400, "E-mail já cadastrado")
    user_id = uid()
    user = {
        "id": user_id,
        "name": req.name,
        "email": req.email.lower(),
        "password_hash": hash_pw(req.password),
        "role": req.role,
        "obra_id": None,
        "created_at": now_iso(),
    }
    await db.users.insert_one(user)
    obra = await db.obras.find_one({}, {"_id": 0})
    if obra:
        await db.users.update_one({"id": user_id}, {"$set": {"obra_id": obra["id"]}})
        user["obra_id"] = obra["id"]
    token = make_token(user_id)
    user.pop("password_hash", None)
    user.pop("_id", None)
    return {"token": token, "user": user}

@api_router.post("/auth/login")
async def login(req: LoginReq):
    if await use_demo_mode():
        u = find_demo_user(req.email.lower())
        if not u or not verify_pw(req.password, u["password_hash"]):
            raise HTTPException(401, "Credenciais inválidas")
        return {"token": make_token(u["id"]), "user": sanitize_user(u)}
    u = await db.users.find_one({"email": req.email.lower()})
    if not u or not verify_pw(req.password, u["password_hash"]):
        raise HTTPException(401, "Credenciais inválidas")
    token = make_token(u["id"])
    u.pop("password_hash", None)
    u.pop("_id", None)
    return {"token": token, "user": u}

@api_router.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    return user


# ====================== COPILOT (CHAT) ======================
async def build_copilot_context(obra_id: Optional[str]) -> str:
    if not obra_id:
        return ""
    obra = await db.obras.find_one({"id": obra_id}, {"_id": 0})
    ncs = await db.nonconformities.find({"obra_id": obra_id, "status": {"$ne": "resolvido"}}, {"_id": 0}).to_list(20)
    inspections = await db.inspections.find({"obra_id": obra_id}, {"_id": 0}).sort("created_at", -1).to_list(10)
    checklists = await db.checklists.find({"obra_id": obra_id}, {"_id": 0}).sort("created_at", -1).to_list(10)
    rdos = await db.rdos.find({"obra_id": obra_id}, {"_id": 0}).sort("created_at", -1).to_list(5)
    ctx = f"[CONTEXTO DA OBRA]\nObra: {obra.get('name') if obra else 'N/A'}\n"
    ctx += f"Endereço: {obra.get('address') if obra else 'N/A'}\n"
    ctx += f"Avanço físico: {obra.get('progress', 0) if obra else 0}%\n"
    ctx += f"Não conformidades abertas: {len(ncs)}\n"
    for n in ncs[:5]:
        ctx += f"  - [{n['severity'].upper()}] {n['title']}\n"
    ctx += f"Inspeções recentes: {len(inspections)}\n"
    ctx += f"Checklists recentes: {len(checklists)}\n"
    ctx += f"RDOs recentes: {len(rdos)}\n"
    for r in rdos[:3]:
        ctx += f"  - {r.get('date', '')}: {r.get('text','')[:120]}\n"
    return ctx

@api_router.post("/copilot/chat")
async def copilot_chat(req: ChatReq, user: dict = Depends(get_current_user)):
    if await use_demo_mode():
        reply_text = f"Resposta demo local: {req.message.strip() or 'mensagem'} — verifique guarda-corpo, EPI e alinhamento do pavimento."
        demo_store.setdefault("chat_messages", []).extend([
            {"id": uid(), "session_id": req.session_id, "user_id": user["id"], "role": "user", "content": req.message, "created_at": now_iso()},
            {"id": uid(), "session_id": req.session_id, "user_id": user["id"], "role": "assistant", "content": reply_text, "created_at": now_iso()},
        ])
        save_demo_store()
        return {"message": reply_text, "id": "msg-demo"}

    msg_user = {
        "id": uid(),
        "session_id": req.session_id,
        "user_id": user["id"],
        "role": "user",
        "content": req.message,
        "created_at": now_iso(),
    }
    await db.chat_messages.insert_one(dict(msg_user))

    ctx = await build_copilot_context(user.get("obra_id"))
    system = (
        "Você é o 'Engenheiro de Campo IA', um copiloto inteligente especializado em Engenharia Civil "
        "brasileira, obras e construção. Responda sempre em português do Brasil, de forma técnica, "
        "objetiva e útil para engenheiros, mestres de obra, técnicos de segurança e diretores. "
        "Use normas brasileiras (NBR, NR-6, NR-18, NR-35) quando relevante. "
        "Seja conciso, use listas e formatação markdown quando ajudar. "
        f"\n\n{ctx}"
    )
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=req.session_id,
        system_message=system,
    ).with_model("anthropic", "claude-sonnet-4-6")

    try:
        reply = await chat.send_message(UserMessage(text=req.message))
        reply_text = reply if isinstance(reply, str) else str(reply)
    except Exception as e:
        logger.exception("Copilot error")
        raise HTTPException(500, f"Erro do copiloto: {e}")

    msg_ai = {
        "id": uid(),
        "session_id": req.session_id,
        "user_id": user["id"],
        "role": "assistant",
        "content": reply_text,
        "created_at": now_iso(),
    }
    await db.chat_messages.insert_one(dict(msg_ai))
    msg_ai.pop("_id", None)
    return {"message": reply_text, "id": msg_ai["id"]}

@api_router.get("/copilot/history/{session_id}")
async def copilot_history(session_id: str, user: dict = Depends(get_current_user)):
    if await use_demo_mode():
        msgs = [m for m in demo_store.get("chat_messages", []) if m.get("session_id") == session_id and m.get("user_id") == user["id"]]
        return {"messages": msgs}
    msgs = await db.chat_messages.find(
        {"session_id": session_id, "user_id": user["id"]}, {"_id": 0}
    ).sort("created_at", 1).to_list(500)
    return {"messages": msgs}


# ====================== RDO (VOICE DAILY REPORT) ======================
@api_router.post("/rdo/transcribe")
async def rdo_transcribe(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    if await use_demo_mode():
        return {
            "transcript": "Transcrição demo local. Hoje houve concretagem, clima ensolarado e 8 trabalhadores.",
            "structured": {"text": "Transcrição demo local. Hoje houve concretagem, clima ensolarado e 8 trabalhadores.", "weather": "ensolarado", "workers_count": 8, "activities": ["Concretagem", "Organização do canteiro"], "summary": "Resumo demo local"},
        }
    contents = await file.read()
    suffix = Path(file.filename or "audio.m4a").suffix or ".m4a"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(contents)
        tmp_path = tmp.name
    try:
        stt = OpenAISpeechToText(api_key=EMERGENT_LLM_KEY)
        result = stt.transcribe(file=tmp_path, model="whisper-1", response_format="json", language="pt")
        text = getattr(result, "text", None) or (result.get("text") if isinstance(result, dict) else str(result))
    except Exception as e:
        logger.exception("Whisper error")
        raise HTTPException(500, f"Erro na transcrição: {e}")
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass

    system = (
        "Você é um assistente que estrutura RDOs (Relatórios Diários de Obra) a partir de transcrições de áudio. "
        "Extraia informações e retorne APENAS JSON válido (sem markdown) com o formato: "
        '{"text":"...","weather":"...","workers_count":0,"activities":["..."],"incidents":"...","summary":"..."}. '
        "Preencha os campos com base na transcrição. Português BR."
    )
    chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=f"rdo-{uid()}", system_message=system).with_model("anthropic", "claude-sonnet-4-6")
    try:
        raw = await chat.send_message(UserMessage(text=f"Transcrição: {text}"))
        cleaned = raw.strip().replace("```json", "").replace("```", "").strip()
        structured = json.loads(cleaned)
    except Exception:
        structured = {"text": text, "activities": [], "summary": text[:200]}
    return {"transcript": text, "structured": structured}

@api_router.post("/rdo")
async def rdo_create(req: RDOCreate, user: dict = Depends(get_current_user)):
    if await use_demo_mode():
        rdo = {"id": uid(), "obra_id": req.obra_id, "user_id": user["id"], "user_name": user["name"], "text": req.text, "voice_transcript": req.voice_transcript, "weather": req.weather, "workers_count": req.workers_count, "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "created_at": now_iso()}
        demo_store.setdefault("rdos", []).insert(0, rdo)
        save_demo_store()
        return rdo
    rdo = {
        "id": uid(),
        "obra_id": req.obra_id,
        "user_id": user["id"],
        "user_name": user["name"],
        "text": req.text,
        "voice_transcript": req.voice_transcript,
        "weather": req.weather,
        "workers_count": req.workers_count,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "created_at": now_iso(),
    }
    await db.rdos.insert_one(dict(rdo))
    rdo.pop("_id", None)
    return rdo

@api_router.get("/rdo")
async def rdo_list(user: dict = Depends(get_current_user)):
    if await use_demo_mode():
        obra_id = user.get("obra_id")
        items = [item for item in demo_store.get("rdos", []) if item.get("obra_id") == obra_id]
        return {"items": items}
    obra_id = user.get("obra_id")
    items = await db.rdos.find({"obra_id": obra_id}, {"_id": 0}).sort("created_at", -1).to_list(200)
    return {"items": items}


# ====================== PHOTOS + AI ANALYSIS ======================
def _strip_data_url(b64: str) -> tuple[str, str]:
    """Return (mime, pure_b64)."""
    mime = "image/jpeg"
    if b64.startswith("data:"):
        header, data = b64.split(",", 1)
        if ";" in header:
            mime = header.split(":")[1].split(";")[0]
        return mime, data
    return mime, b64

async def analyze_image_with_ai(image_b64: str, mode: str = "photo") -> dict:
    mime, pure = _strip_data_url(image_b64)
    if mode == "inspection":
        system = (
            "Você é um inspetor de obras especialista em NR-18 e segurança do trabalho. "
            "Analise a foto e retorne APENAS JSON válido (sem markdown) no formato: "
            '{"issues":[{"title":"...","severity":"baixa|media|alta|critica","corrective_action":"..."}],'
            '"pavimento":"...","ambiente":"...","servico":"...","summary":"..."}. '
            "Detecte: falta de EPI, falta de guarda-corpo, armadura incorreta, fissuras, segregação, "
            "problemas de acabamento. Se não houver problemas, retorne issues: []."
        )
        prompt = "Analise esta foto do canteiro de obras e identifique problemas técnicos e de segurança."
    else:
        system = (
            "Você é um assistente que classifica fotos de canteiro de obras. Retorne APENAS JSON válido "
            "(sem markdown) no formato: "
            '{"pavimento":"...","ambiente":"...","servico":"...","categoria":"estrutura|acabamento|instalacoes|fundacao|seguranca|outros",'
            '"tags":["tag1","tag2"],"summary":"..."}. Português BR.'
        )
        prompt = "Classifique esta foto do canteiro de obras."
    chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=f"vision-{uid()}", system_message=system).with_model("openai", "gpt-4o")
    msg = UserMessage(text=prompt, file_contents=[FileContent(content_type=mime, file_content_base64=pure)])
    try:
        raw = await chat.send_message(msg)
        cleaned = raw.strip().replace("```json", "").replace("```", "").strip()
        return json.loads(cleaned)
    except Exception as e:
        logger.warning(f"Vision parse fail: {e}")
        return {"tags": [], "summary": "Análise indisponível", "issues": []}

@api_router.post("/photos")
async def photo_create(req: PhotoCreate, user: dict = Depends(get_current_user)):
    analysis = await analyze_image_with_ai(req.image_base64, mode="photo")
    photo = {
        "id": uid(),
        "obra_id": req.obra_id,
        "user_id": user["id"],
        "user_name": user["name"],
        "image_base64": req.image_base64 if req.image_base64.startswith("data:") else f"data:image/jpeg;base64,{req.image_base64}",
        "note": req.note,
        "analysis": analysis,
        "tags": analysis.get("tags", []),
        "created_at": now_iso(),
    }
    await db.photos.insert_one(dict(photo))
    photo.pop("_id", None)
    return photo

@api_router.get("/photos")
async def photo_list(user: dict = Depends(get_current_user)):
    obra_id = user.get("obra_id")
    items = await db.photos.find({"obra_id": obra_id}, {"_id": 0}).sort("created_at", -1).to_list(300)
    return {"items": items}

@api_router.post("/inspections/analyze")
async def inspection_analyze(req: InspectionCreate, user: dict = Depends(get_current_user)):
    analysis = await analyze_image_with_ai(req.image_base64, mode="inspection")
    insp = {
        "id": uid(),
        "obra_id": req.obra_id,
        "user_id": user["id"],
        "user_name": user["name"],
        "image_base64": req.image_base64 if req.image_base64.startswith("data:") else f"data:image/jpeg;base64,{req.image_base64}",
        "location": req.location,
        "analysis": analysis,
        "created_at": now_iso(),
    }
    await db.inspections.insert_one(dict(insp))
    # Auto-create NCs for critical/high issues
    for issue in analysis.get("issues", []):
        if issue.get("severity") in ("alta", "critica"):
            nc = {
                "id": uid(),
                "obra_id": req.obra_id,
                "user_id": user["id"],
                "user_name": user["name"],
                "title": issue.get("title", "Ocorrência detectada"),
                "description": issue.get("corrective_action", ""),
                "severity": issue.get("severity", "alta"),
                "status": "aberta",
                "auto_generated": True,
                "inspection_id": insp["id"],
                "created_at": now_iso(),
            }
            await db.nonconformities.insert_one(dict(nc))
    insp.pop("_id", None)
    return insp

@api_router.get("/inspections")
async def inspections_list(user: dict = Depends(get_current_user)):
    obra_id = user.get("obra_id")
    items = await db.inspections.find({"obra_id": obra_id}, {"_id": 0}).sort("created_at", -1).to_list(200)
    return {"items": items}


# ====================== CHECKLISTS ======================
CHECKLIST_TEMPLATES = {
    "alvenaria": ["Prumo", "Nível", "Alinhamento", "Amarração", "Espessura de junta", "Limpeza"],
    "concretagem": ["Slump test", "Vibração", "Cura", "Armadura conferida", "Fôrma limpa", "Cobrimento adequado"],
    "impermeabilizacao": ["Regularização", "Aplicação", "Teste de estanqueidade", "Proteção mecânica", "Ralos e passagens"],
    "revestimento_ceramico": ["Chapisco", "Emboço", "Alinhamento", "Junta de assentamento", "Rejunte"],
    "eletrica": ["Eletrodutos", "Caixas de passagem", "Fiação por bitola", "Aterramento", "Identificação"],
    "hidraulica": ["Traçado", "Teste de pressão", "Fixações", "Declividade", "Registros"],
    "estrutura": ["Armadura", "Fôrmas", "Escoramento", "Cobrimento", "Concreto"],
}

@api_router.post("/checklists/generate")
async def checklist_generate(req: ChecklistGenReq, user: dict = Depends(get_current_user)):
    key = req.service_type.lower().strip().replace(" ", "_")
    items = CHECKLIST_TEMPLATES.get(key)
    if not items:
        # Use Claude to generate custom items
        system = (
            "Você é engenheiro civil brasileiro. Gere um checklist de qualidade e segurança para o serviço "
            "indicado. Retorne APENAS JSON válido (sem markdown): "
            '{"items":["item1","item2","..."]}. Português BR. Máximo 10 itens.'
        )
        chat = LlmChat(api_key=EMERGENT_LLM_KEY, session_id=f"chk-{uid()}", system_message=system).with_model("anthropic", "claude-sonnet-4-6")
        try:
            raw = await chat.send_message(UserMessage(text=f"Serviço: {req.service_type}"))
            cleaned = raw.strip().replace("```json", "").replace("```", "").strip()
            items = json.loads(cleaned).get("items", [])
        except Exception:
            items = ["Verificação geral", "Segurança", "Qualidade do serviço"]
    checklist = {
        "id": uid(),
        "obra_id": req.obra_id,
        "user_id": user["id"],
        "user_name": user["name"],
        "service_type": req.service_type,
        "items": [{"id": uid(), "title": t, "status": "pendente", "note": ""} for t in items],
        "status": "em_andamento",
        "created_at": now_iso(),
    }
    await db.checklists.insert_one(dict(checklist))
    checklist.pop("_id", None)
    return checklist

@api_router.get("/checklists")
async def checklists_list(user: dict = Depends(get_current_user)):
    obra_id = user.get("obra_id")
    items = await db.checklists.find({"obra_id": obra_id}, {"_id": 0}).sort("created_at", -1).to_list(200)
    return {"items": items}

@api_router.get("/checklists/{cid}")
async def checklist_get(cid: str, user: dict = Depends(get_current_user)):
    c = await db.checklists.find_one({"id": cid}, {"_id": 0})
    if not c:
        raise HTTPException(404, "Checklist não encontrado")
    return c

@api_router.post("/checklists/{cid}/update-item")
async def checklist_update_item(cid: str, upd: ChecklistItemUpdate, user: dict = Depends(get_current_user)):
    c = await db.checklists.find_one({"id": cid})
    if not c:
        raise HTTPException(404, "Checklist não encontrado")
    for it in c["items"]:
        if it["id"] == upd.item_id:
            it["status"] = upd.status
            it["note"] = upd.note or ""
    all_ok = all(i["status"] in ("ok", "na") for i in c["items"])
    any_nok = any(i["status"] == "nok" for i in c["items"])
    status = "concluido" if all_ok else ("reprovado" if any_nok else "em_andamento")
    await db.checklists.update_one({"id": cid}, {"$set": {"items": c["items"], "status": status}})
    updated = await db.checklists.find_one({"id": cid}, {"_id": 0})
    return updated


# ====================== NON-CONFORMITIES ======================
@api_router.post("/nc")
async def nc_create(req: NCCreate, user: dict = Depends(get_current_user)):
    nc = {
        "id": uid(),
        "obra_id": req.obra_id,
        "user_id": user["id"],
        "user_name": user["name"],
        "title": req.title,
        "description": req.description,
        "severity": req.severity,
        "location": req.location,
        "photo_id": req.photo_id,
        "status": "aberta",
        "auto_generated": False,
        "created_at": now_iso(),
    }
    await db.nonconformities.insert_one(dict(nc))
    nc.pop("_id", None)
    return nc

@api_router.get("/nc")
async def nc_list(user: dict = Depends(get_current_user)):
    obra_id = user.get("obra_id")
    items = await db.nonconformities.find({"obra_id": obra_id}, {"_id": 0}).sort("created_at", -1).to_list(300)
    return {"items": items}

@api_router.post("/nc/{nc_id}/resolve")
async def nc_resolve(nc_id: str, user: dict = Depends(get_current_user)):
    await db.nonconformities.update_one({"id": nc_id}, {"$set": {"status": "resolvido", "resolved_at": now_iso()}})
    return {"ok": True}


# ====================== EPIs (PPE) ======================
@api_router.post("/epis")
async def epi_create(req: EPICreate, user: dict = Depends(get_current_user)):
    dd = datetime.fromisoformat(req.delivery_date) if "T" in req.delivery_date else datetime.strptime(req.delivery_date, "%Y-%m-%d")
    expiry = dd + timedelta(days=req.expiry_days)
    epi = {
        "id": uid(),
        "obra_id": req.obra_id,
        "user_id": user["id"],
        "worker_name": req.worker_name,
        "worker_company": req.worker_company,
        "worker_role": req.worker_role,
        "epi_type": req.epi_type,
        "delivery_date": dd.strftime("%Y-%m-%d"),
        "expiry_date": expiry.strftime("%Y-%m-%d"),
        "signature_base64": req.signature_base64,
        "created_at": now_iso(),
    }
    await db.epis.insert_one(dict(epi))
    epi.pop("_id", None)
    return epi

@api_router.get("/epis")
async def epi_list(user: dict = Depends(get_current_user)):
    obra_id = user.get("obra_id")
    items = await db.epis.find({"obra_id": obra_id}, {"_id": 0}).sort("created_at", -1).to_list(300)
    today = datetime.now(timezone.utc).date()
    for it in items:
        try:
            exp = datetime.strptime(it["expiry_date"], "%Y-%m-%d").date()
            days = (exp - today).days
            it["days_to_expiry"] = days
            it["alert"] = days < 15
        except Exception:
            it["days_to_expiry"] = None
            it["alert"] = False
    return {"items": items}


# ====================== QUALITY (FVS/FVM) ======================
@api_router.post("/quality")
async def quality_create(req: QualityCreate, user: dict = Depends(get_current_user)):
    q = {
        "id": uid(),
        "obra_id": req.obra_id,
        "user_id": user["id"],
        "user_name": user["name"],
        "type": req.type,
        "service": req.service,
        "location": req.location,
        "result": req.result,
        "notes": req.notes,
        "created_at": now_iso(),
    }
    await db.quality.insert_one(dict(q))
    q.pop("_id", None)
    return q

@api_router.get("/quality")
async def quality_list(user: dict = Depends(get_current_user)):
    obra_id = user.get("obra_id")
    items = await db.quality.find({"obra_id": obra_id}, {"_id": 0}).sort("created_at", -1).to_list(300)
    return {"items": items}


# ====================== DASHBOARD ======================
@api_router.get("/dashboard")
async def dashboard(user: dict = Depends(get_current_user)):
    obra_id = user.get("obra_id")
    if not obra_id:
        return {"obra": None, "kpis": {}}
    obra = await db.obras.find_one({"id": obra_id}, {"_id": 0})
    nc_open = await db.nonconformities.count_documents({"obra_id": obra_id, "status": {"$ne": "resolvido"}})
    nc_total = await db.nonconformities.count_documents({"obra_id": obra_id})
    nc_critical = await db.nonconformities.count_documents({"obra_id": obra_id, "severity": "critica", "status": {"$ne": "resolvido"}})
    checklists_done = await db.checklists.count_documents({"obra_id": obra_id, "status": "concluido"})
    checklists_total = await db.checklists.count_documents({"obra_id": obra_id})
    inspections = await db.inspections.count_documents({"obra_id": obra_id})
    photos = await db.photos.count_documents({"obra_id": obra_id})
    rdos = await db.rdos.count_documents({"obra_id": obra_id})
    epis = await db.epis.count_documents({"obra_id": obra_id})
    quality_ok = await db.quality.count_documents({"obra_id": obra_id, "result": "aprovado"})
    quality_total = await db.quality.count_documents({"obra_id": obra_id})

    # EPI alerts (expiring)
    today = datetime.now(timezone.utc).date()
    all_epis = await db.epis.find({"obra_id": obra_id}, {"_id": 0}).to_list(500)
    epi_alerts = 0
    for e in all_epis:
        try:
            exp = datetime.strptime(e["expiry_date"], "%Y-%m-%d").date()
            if (exp - today).days < 15:
                epi_alerts += 1
        except Exception:
            pass

    return {
        "obra": obra,
        "kpis": {
            "progress": obra.get("progress", 0) if obra else 0,
            "nc_open": nc_open,
            "nc_total": nc_total,
            "nc_critical": nc_critical,
            "checklists_done": checklists_done,
            "checklists_total": checklists_total,
            "inspections": inspections,
            "photos": photos,
            "rdos": rdos,
            "epis": epis,
            "epi_alerts": epi_alerts,
            "quality_ok": quality_ok,
            "quality_total": quality_total,
            "quality_rate": round((quality_ok / quality_total * 100) if quality_total else 0, 1),
        },
    }

@api_router.get("/alerts")
async def alerts_list(user: dict = Depends(get_current_user)):
    obra_id = user.get("obra_id")
    alerts = []
    # Critical NCs
    ncs = await db.nonconformities.find({"obra_id": obra_id, "severity": {"$in": ["alta", "critica"]}, "status": {"$ne": "resolvido"}}, {"_id": 0}).to_list(50)
    for n in ncs:
        alerts.append({
            "id": n["id"],
            "type": "nc",
            "severity": n["severity"],
            "title": n["title"],
            "description": n.get("description", ""),
            "created_at": n["created_at"],
        })
    # Expiring EPIs
    today = datetime.now(timezone.utc).date()
    all_epis = await db.epis.find({"obra_id": obra_id}, {"_id": 0}).to_list(500)
    for e in all_epis:
        try:
            exp = datetime.strptime(e["expiry_date"], "%Y-%m-%d").date()
            days = (exp - today).days
            if days < 15:
                alerts.append({
                    "id": e["id"],
                    "type": "epi",
                    "severity": "critica" if days < 0 else "alta",
                    "title": f"EPI vencendo: {e['epi_type']}",
                    "description": f"{e['worker_name']} — {'Vencido há ' + str(-days) + ' dias' if days < 0 else 'Vence em ' + str(days) + ' dias'}",
                    "created_at": e["created_at"],
                })
        except Exception:
            pass
    alerts.sort(key=lambda a: (0 if a["severity"] == "critica" else 1, a["created_at"]), reverse=False)
    return {"items": alerts}


# ====================== OBRA ======================
@api_router.get("/obras")
async def obras_list(user: dict = Depends(get_current_user)):
    items = await db.obras.find({}, {"_id": 0}).to_list(50)
    return {"items": items}


# ====================== SEED ======================
@api_router.post("/seed")
async def seed():
    if await use_demo_mode():
        if demo_store.get("obra") and demo_store.get("obra", {}).get("seeded"):
            return {"ok": True, "already_seeded": True, "obra_id": demo_store["obra"]["id"]}

        obra_id = demo_store.get("obra", {}).get("id") or uid()
        demo_store["obra"] = {
            **demo_store.get("obra", {}),
            "id": obra_id,
            "name": "Residencial Vila Nova",
            "address": "Av. Paulista, 1500 - São Paulo/SP",
            "progress": 62,
            "start_date": "2025-08-01",
            "end_date": "2026-12-15",
            "seeded": True,
            "created_at": now_iso(),
        }

        demo_store.setdefault("users", [])
        for user in demo_store["users"]:
            user["obra_id"] = obra_id

        demo_store.setdefault("nonconformities", [])
        if not any(item.get("title", "").startswith("Falta de guarda-corpo") for item in demo_store["nonconformities"]):
            demo_store["nonconformities"].extend([
                {"id": uid(), "obra_id": obra_id, "user_id": "seed", "user_name": "Sistema", "title": "Falta de guarda-corpo no pavimento 5", "description": "Ausência de proteção coletiva na periferia da laje.", "severity": "critica", "status": "aberta", "auto_generated": False, "created_at": now_iso()},
                {"id": uid(), "obra_id": obra_id, "user_id": "seed", "user_name": "Sistema", "title": "Fissuras na alvenaria do 3º andar", "description": "Fissuras horizontais superiores a 2mm.", "severity": "alta", "status": "aberta", "auto_generated": False, "created_at": now_iso()},
            ])

        demo_store.setdefault("rdos", [])
        if not any(item.get("text", "").startswith("Concretagem") for item in demo_store["rdos"]):
            demo_store["rdos"].extend([
                {"id": uid(), "obra_id": obra_id, "user_id": "seed", "user_name": "Sistema", "text": "Concretagem dos pilares P1 a P8. Equipe de 14 trabalhadores. Clima ensolarado. Sem incidentes.", "weather": "ensolarado", "workers_count": 14, "date": "2026-05-14", "created_at": now_iso()},
            ])

        demo_store.setdefault("checklists", [])
        if not any(item.get("service_type") == "alvenaria" for item in demo_store["checklists"]):
            demo_store["checklists"].extend([
                {"id": uid(), "obra_id": obra_id, "user_id": "seed", "user_name": "Sistema", "service_type": "alvenaria", "items": [{"id": uid(), "title": "Prumo", "status": "pendente", "note": ""}, {"id": uid(), "title": "Nível", "status": "pendente", "note": ""}], "status": "em_andamento", "created_at": now_iso()},
            ])

        demo_store.setdefault("inspections", [])
        if not any(item.get("location") == "Pavimento 2" for item in demo_store["inspections"]):
            demo_store["inspections"].extend([
                {"id": uid(), "obra_id": obra_id, "user_id": "seed", "user_name": "Sistema", "image_base64": "", "location": "Pavimento 2", "analysis": {"issues": [], "summary": "Análise demo local"}, "created_at": now_iso()},
            ])

        demo_store.setdefault("photos", [])
        demo_store.setdefault("epis", [])
        demo_store.setdefault("quality", [])
        save_demo_store()
        return {"ok": True, "obra_id": obra_id, "demo_login": "engenheiro@demo.com / demo123"}

    # Idempotent: skip if already seeded
    existing = await db.obras.find_one({"seeded": True})
    if existing:
        return {"ok": True, "already_seeded": True, "obra_id": existing["id"]}

    obra_id = uid()
    obra = {
        "id": obra_id,
        "name": "Residencial Vila Nova",
        "address": "Av. Paulista, 1500 - São Paulo/SP",
        "progress": 62,
        "start_date": "2025-08-01",
        "end_date": "2026-12-15",
        "seeded": True,
        "created_at": now_iso(),
    }
    await db.obras.insert_one(dict(obra))

    # Users - demo accounts
    demo_users = [
        ("Ana Silva", "engenheiro@demo.com", "demo123", "engenheiro"),
        ("Pedro Costa", "estagiario@demo.com", "demo123", "estagiario"),
        ("Carlos Souza", "mestre@demo.com", "demo123", "mestre_obras"),
        ("Roberto Lima", "seguranca@demo.com", "demo123", "tec_seguranca"),
        ("Marcia Oliveira", "diretor@demo.com", "demo123", "diretor"),
    ]
    for name, email, pw, role in demo_users:
        exists = await db.users.find_one({"email": email})
        if not exists:
            await db.users.insert_one({
                "id": uid(),
                "name": name,
                "email": email,
                "password_hash": hash_pw(pw),
                "role": role,
                "obra_id": obra_id,
                "created_at": now_iso(),
            })

    # NCs
    ncs_data = [
        ("Falta de guarda-corpo no pavimento 5", "Ausência de proteção coletiva na periferia da laje.", "critica"),
        ("Fissuras na alvenaria do 3º andar", "Fissuras horizontais superiores a 2mm.", "alta"),
        ("Segregação do concreto no pilar P12", "Detectada segregação na base do pilar.", "media"),
        ("Trabalhador sem capacete no térreo", "Colaborador identificado sem EPI obrigatório.", "alta"),
    ]
    for title, desc, sev in ncs_data:
        await db.nonconformities.insert_one({
            "id": uid(), "obra_id": obra_id, "user_id": "seed", "user_name": "Sistema",
            "title": title, "description": desc, "severity": sev, "status": "aberta",
            "auto_generated": False, "created_at": now_iso(),
        })

    # RDOs
    for i, (d, txt, w) in enumerate([
        ("2026-05-14", "Concretagem dos pilares P1 a P8. Equipe de 14 trabalhadores. Clima ensolarado. Sem incidentes.", "ensolarado"),
        ("2026-05-13", "Execução de alvenaria no pavimento 4. 8 pedreiros ativos. Chuva leve pela manhã.", "chuvoso"),
        ("2026-05-12", "Impermeabilização do reservatório superior. Teste de estanqueidade previsto para amanhã.", "nublado"),
    ]):
        await db.rdos.insert_one({
            "id": uid(), "obra_id": obra_id, "user_id": "seed", "user_name": "Sistema",
            "text": txt, "weather": w, "workers_count": 14 - i * 2, "date": d, "created_at": now_iso(),
        })

    # Checklists
    for svc in ["alvenaria", "concretagem", "impermeabilizacao"]:
        items = CHECKLIST_TEMPLATES[svc]
        await db.checklists.insert_one({
            "id": uid(), "obra_id": obra_id, "user_id": "seed", "user_name": "Sistema",
            "service_type": svc,
            "items": [{"id": uid(), "title": t, "status": "pendente", "note": ""} for t in items],
            "status": "em_andamento", "created_at": now_iso(),
        })

    # EPIs
    workers = [
        ("João Pereira", "Construtora ABC", "Pedreiro"),
        ("Miguel Santos", "Construtora ABC", "Servente"),
        ("Lucas Ferreira", "Elétrica XYZ", "Eletricista"),
        ("Bruno Almeida", "Construtora ABC", "Carpinteiro"),
    ]
    epi_types = ["Capacete", "Botina de segurança", "Luvas", "Óculos de proteção", "Cinto de segurança"]
    import random
    random.seed(42)
    for w in workers:
        for et in random.sample(epi_types, 3):
            dd = datetime.now(timezone.utc) - timedelta(days=random.randint(30, 180))
            days = random.choice([90, 180, 365])
            exp = dd + timedelta(days=days)
            await db.epis.insert_one({
                "id": uid(), "obra_id": obra_id, "user_id": "seed",
                "worker_name": w[0], "worker_company": w[1], "worker_role": w[2],
                "epi_type": et, "delivery_date": dd.strftime("%Y-%m-%d"),
                "expiry_date": exp.strftime("%Y-%m-%d"), "signature_base64": None,
                "created_at": now_iso(),
            })

    # Quality
    for i, (t, s, r) in enumerate([
        ("FVS", "Alvenaria - 3º Pav", "aprovado"),
        ("FVS", "Concretagem - Pilares", "aprovado"),
        ("FVM", "Concreto usinado FCK30", "aprovado"),
        ("FVS", "Impermeabilização", "reprovado"),
    ]):
        await db.quality.insert_one({
            "id": uid(), "obra_id": obra_id, "user_id": "seed", "user_name": "Sistema",
            "type": t, "service": s, "location": f"Pav {i+1}", "result": r,
            "notes": "Inspeção seed", "created_at": now_iso(),
        })

    return {"ok": True, "obra_id": obra_id, "demo_login": "engenheiro@demo.com / demo123"}


@api_router.get("/")
async def root():
    return {"message": "Engenheiro de Campo IA API", "status": "ok"}


# ====================== APP ======================
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def _startup():
    try:
        await db.users.create_index("email", unique=True)
    except Exception:
        pass
    logger.info("Backend up")


@app.on_event("shutdown")
async def _shutdown():
    client.close()
