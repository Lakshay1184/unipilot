"""Small, explicit API surface used by the first UniPilot frontend."""

from datetime import datetime, timezone
import asyncio
import json
import logging
import re
import uuid
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from bs4 import BeautifulSoup

from backend.app.config.settings import settings

logger = logging.getLogger(__name__)
router = APIRouter()

MMDU_SCOPE = (
    "You are UniPilot, an MMDU university assistant. Only answer questions about "
    "MMDU, academics, exams, attendance, fees, notices, facilities, admissions, "
    "procedures, or university events. If the question is unrelated, reply exactly: "
    "\"I'm UniPilot, your MMDU university assistant. I can only help with MMDU-related "
    "questions and university student activities.\" Do not invent facts; say when "
    "verified MMDU source material is unavailable."
)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class DraftRequest(BaseModel):
    recipient: str = Field(min_length=1, max_length=255)
    purpose: str = Field(min_length=1, max_length=500)
    details: str = Field(default="", max_length=4000)


class ProfileRequest(BaseModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    roll_number: str = ""
    course: str = ""
    department: str = ""
    semester: str = ""
    date_of_birth: str = ""
    address: str = ""
    linkedin: str = ""


class AutofillRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2000)


class AutofillSubmitRequest(BaseModel):
    session_id: str
    manual_values: dict[str, str] = Field(default_factory=dict)


class AttendanceRequest(BaseModel):
    subject: str = Field(min_length=1)
    total: int = Field(ge=0)
    attended: int = Field(ge=0)


DATA_DIR = Path(__file__).resolve().parents[4] / "backend" / "data"
PROFILE_FILE = DATA_DIR / "profile.json"
INDEX_FILE = DATA_DIR / "mmdu_index.json"
ATTENDANCE_FILE = DATA_DIR / "attendance.json"
DATA_DIR.mkdir(parents=True, exist_ok=True)
AUTOFILL_SESSIONS: dict[str, dict[str, object]] = {}


def _profile() -> dict[str, str]:
    if not PROFILE_FILE.exists():
        return {}
    try:
        return json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _save_profile(profile: dict[str, str]) -> dict[str, str]:
    cleaned = {key: str(value).strip() for key, value in profile.items() if str(value).strip()}
    PROFILE_FILE.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2), encoding="utf-8")
    return cleaned


def _required_profile_fields(profile: dict[str, str]) -> list[str]:
    required = ["full_name", "email", "phone", "roll_number", "course", "department", "semester"]
    return [field for field in required if not profile.get(field)]


def _load_index() -> list[dict[str, str]]:
    if not INDEX_FILE.exists():
        return []
    try:
        return json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def _search_index(query: str, limit: int = 5) -> list[dict[str, str]]:
    documents = _load_index()
    if not documents:
        return []
    terms = set(re.findall(r"[a-z0-9]+", query.lower()))
    ranked: list[tuple[int, dict[str, str]]] = []
    for document in documents:
        text = (document.get("title", "") + " " + document.get("text", "")).lower()
        score = sum(text.count(term) for term in terms)
        if score:
            ranked.append((score, document))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in ranked[:limit]]


async def _generate(messages: list[dict[str, str]]) -> str:
    provider_name = "Groq" if settings.GROQ_API_KEY else "Mistral"
    api_key = settings.GROQ_API_KEY or settings.MISTRAL_API_KEY
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="No LLM provider is configured. Set GROQ_API_KEY to enable AI generation.",
        )
    if settings.GROQ_API_KEY:
        url = "https://api.groq.com/openai/v1/chat/completions"
        model = settings.GROQ_MODEL
    else:
        url = "https://api.mistral.ai/v1/chat/completions"
        model = settings.MISTRAL_MODEL
    async with httpx.AsyncClient(timeout=45) as client:
        response = await client.post(
            url,
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": model, "messages": messages, "temperature": 0.2},
        )
    if response.is_error:
        logger.error("%s request failed with status %s", provider_name, response.status_code)
        raise HTTPException(status_code=502, detail=f"{provider_name} could not complete the request.")
    payload = response.json()
    try:
        return payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise HTTPException(status_code=502, detail=f"{provider_name} returned an invalid response.") from exc


@router.post("/chat")
async def chat(request: ChatRequest) -> dict[str, object]:
    profile = _profile()
    missing = _required_profile_fields(profile)
    sources = _search_index(request.message)
    source_context = "\n\n".join(
        f"Source: {item.get('url', '')}\nTitle: {item.get('title', '')}\n{item.get('text', '')[:1800]}"
        for item in sources
    )
    onboarding = ""
    if missing:
        onboarding = (
            "Before acting on personal tasks or form filling, ask the user to provide "
            f"these missing personal details: {', '.join(missing)}. Save them through "
            "the profile workflow instead of guessing."
        )
    system_prompt = MMDU_SCOPE + "\n" + onboarding
    if source_context:
        system_prompt += "\nVerified MMDU index context:\n" + source_context
    elif "MMDU" in request.message.upper() or "UNIVERSITY" in request.message.upper():
        system_prompt += "\nNo matching source was found in the local MMDU index. Say so clearly."
    answer = await _generate(
        [{"role": "system", "content": system_prompt}, {"role": "user", "content": request.message}]
    )
    return {
        "message": answer,
        "sources": [{"title": item["title"], "url": item["url"]} for item in sources],
        "agent_used": "groq-knowledge-agent",
        "missing_profile_fields": missing,
        "created_at": datetime.now(timezone.utc),
    }


@router.post("/email/draft")
async def email_draft(request: DraftRequest) -> dict[str, str]:
    profile = _profile()
    missing = _required_profile_fields(profile)
    if missing:
        raise HTTPException(
            status_code=409,
            detail=f"Please complete your profile before generating personalized writing. Missing: {', '.join(missing)}",
        )
    profile_context = json.dumps(profile, ensure_ascii=False)
    prompt = (
        f"Write a concise, respectful university email.\nRecipient: {request.recipient}\n"
        f"Purpose: {request.purpose}\nDetails: {request.details}\n"
        f"Use only this saved student profile information: {profile_context}\n"
        "Include a subject line, greeting, body, and sign-off. Do not invent missing student facts."
    )
    content = await _generate(
        [{"role": "system", "content": "You are UniPilot's university writing assistant."}, {"role": "user", "content": prompt}]
    )
    return {"content": content, "gmail_connected": "false"}


@router.get("/updates")
async def updates() -> dict[str, object]:
    return {
        "items": [],
        "source": settings.MMDU_BASE_URL,
        "message": "No verified MMDU updates have been ingested yet.",
    }


@router.get("/profile")
async def get_profile() -> dict[str, object]:
    profile = _profile()
    return {"profile": profile, "missing_fields": _required_profile_fields(profile)}


@router.post("/profile")
async def save_profile(request: ProfileRequest) -> dict[str, object]:
    profile = _save_profile(request.model_dump())
    return {"profile": profile, "missing_fields": _required_profile_fields(profile)}


def _extract_visible_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:12000]


@router.post("/knowledge/ingest")
async def ingest_mmdu() -> dict[str, object]:
    base = settings.MMDU_BASE_URL.rstrip("/") + "/"
    host = urlparse(base).netloc
    queue = [base]
    visited: set[str] = set()
    documents: list[dict[str, str]] = []

    async with httpx.AsyncClient(timeout=25, follow_redirects=True) as client:
        while queue and len(visited) < 80:
            url = queue.pop(0)
            if url in visited:
                continue
            visited.add(url)
            try:
                response = await client.get(url)
                if not response.is_success or "text/html" not in response.headers.get("content-type", ""):
                    continue
            except httpx.HTTPError:
                continue
            soup = BeautifulSoup(response.text, "html.parser")
            title = soup.title.get_text(" ", strip=True) if soup.title else url
            text = _extract_visible_text(response.text)
            if len(text) > 200:
                documents.append({"title": title, "text": text, "url": str(response.url)})
            for anchor in soup.find_all("a", href=True):
                absolute = urljoin(str(response.url), anchor["href"])
                parsed = urlparse(absolute)
                if parsed.netloc == host and absolute not in visited and absolute not in queue:
                    if not re.search(r"\.(?:jpg|jpeg|png|gif|pdf|zip|doc|docx)$", parsed.path, re.I):
                        queue.append(absolute)

    INDEX_FILE.write_text(json.dumps(documents, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"pages_indexed": len(documents), "pages_visited": len(visited), "source": settings.MMDU_BASE_URL}


@router.get("/knowledge/search")
async def search_knowledge(
    q: str = Query(min_length=1),
    limit: int = Query(default=5, ge=1, le=20),
) -> dict[str, object]:
    return {"query": q, "results": _search_index(q, limit)}


TIMETABLE_SUBJECTS = [
    "BCIV-084 · Rural Technology & Community",
    "BCSE-517 · Programming Languages",
    "BCSE-518 · Integrated Project",
    "BCSE-901 · Agentic Artificial Intelligence",
    "BCSE-904 · Deep Learning",
    "BCSE-906 · Explainable Artificial Intelligence",
    "BECE-550 · Internet of Things",
    "PD · Personality Development",
]


def _attendance() -> dict[str, dict[str, int]]:
    if not ATTENDANCE_FILE.exists():
        return {subject: {"total": 0, "attended": 0} for subject in TIMETABLE_SUBJECTS}
    try:
        return json.loads(ATTENDANCE_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {subject: {"total": 0, "attended": 0} for subject in TIMETABLE_SUBJECTS}


@router.get("/attendance")
async def get_attendance() -> dict[str, object]:
    records = _attendance()
    return {"subjects": records, "section": "7G-AIML"}


@router.post("/attendance")
async def update_attendance(request: AttendanceRequest) -> dict[str, object]:
    if request.subject not in TIMETABLE_SUBJECTS:
        raise HTTPException(status_code=400, detail="Subject is not in the 7G-AIML timetable.")
    if request.attended > request.total:
        raise HTTPException(status_code=400, detail="Attended classes cannot exceed total classes.")
    records = _attendance()
    records[request.subject] = {"total": request.total, "attended": request.attended}
    ATTENDANCE_FILE.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"subjects": records, "section": "7G-AIML"}


def _fill_google_form(url: str, profile: dict[str, str]) -> dict[str, object]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="Playwright is not installed.") from exc

    missing = _required_profile_fields(profile)
    if missing:
        return {
            "status": "profile_required",
            "message": f"Complete your personal profile first. Missing: {', '.join(missing)}",
            "missing_fields": missing,
        }

    aliases = {
        "name": profile.get("full_name", ""),
        "full name": profile.get("full_name", ""),
        "email": profile.get("email", ""),
        "phone": profile.get("phone", ""),
        "mobile": profile.get("phone", ""),
        "roll": profile.get("roll_number", ""),
        "enrollment": profile.get("roll_number", ""),
        "registration": profile.get("roll_number", ""),
        "course": profile.get("course", ""),
        "department": profile.get("department", ""),
        "branch": profile.get("department", ""),
        "semester": profile.get("semester", ""),
        "date of birth": profile.get("date_of_birth", ""),
        "address": profile.get("address", ""),
    }

    detected: list[dict[str, object]] = []
    title = ""
    http_status = None
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail="Chromium is not installed for Playwright. Run playwright install chromium.",
            ) from exc
        page = browser.new_page()
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=45000)
            http_status = response.status if response else None
            page.wait_for_timeout(600)
            title = page.title()
            controls = page.locator(
                'input:not([type=hidden]):not([type=submit]):not([type=button]), '
                'textarea, select, [role="textbox"], [role="combobox"]'
            )
            count = controls.count()
            for index in range(count):
                control = controls.nth(index)
                control_type = (control.get_attribute("type") or "text").lower()
                name = control.get_attribute("name") or control.get_attribute("aria-label") or f"field_{index}"
                label = control.get_attribute("aria-label") or ""
                labelled_by = control.get_attribute("aria-labelledby")
                if labelled_by:
                    try:
                        label = " ".join(
                            page.locator(f'[id="{item.strip()}"]').inner_text(timeout=500)
                            for item in labelled_by.split()
                            if page.locator(f'[id="{item.strip()}"]').count()
                        )
                    except Exception:
                        pass
                if not label:
                    try:
                        label = control.evaluate(
                            """el => {
                              let node = el.closest('[role="listitem"]') || el.closest('.Qr7Oae') ||
                                         el.closest('[jscontroller]') || el.parentElement;
                              for (let i = 0; i < 5 && node; i++) {
                                const text = (node.innerText || '').replace(/\\s+/g, ' ').trim();
                                if (text && text.length > 3 && text.length < 500) return text;
                                node = node.parentElement;
                              }
                              return '';
                            }"""
                        )
                    except Exception:
                        label = ""
                lower = f"{name} {label}".lower()
                matched_value = ""
                if re.search(r"\blinkedin\b", lower):
                    matched_value = profile.get("linkedin", "")
                elif re.search(r"\broll\b|\benrollment\b|\bregistration\b", lower):
                    matched_value = profile.get("roll_number", "")
                elif re.search(r"\bemail\b|\be-mail\b", lower):
                    matched_value = profile.get("email", "")
                elif re.search(r"\bmobile\b|\bphone\b|\bcontact\b", lower):
                    matched_value = profile.get("phone", "")
                elif re.search(r"\bname\b", lower):
                    matched_value = profile.get("full_name", "")
                elif re.search(r"\bcourse\b", lower):
                    matched_value = profile.get("course", "")
                elif re.search(r"\bdepartment\b|\bbranch\b", lower):
                    matched_value = profile.get("department", "")
                elif re.search(r"\bsemester\b", lower):
                    matched_value = profile.get("semester", "")
                elif re.search(r"\baddress\b", lower):
                    matched_value = profile.get("address", "")
                elif re.search(r"\bdate of birth\b|\bdob\b", lower):
                    matched_value = profile.get("date_of_birth", "")
                filled = False
                if control_type not in ("file", "submit", "button", "hidden", "checkbox", "radio") and matched_value:
                    try:
                        control.fill(matched_value)
                        filled = True
                    except Exception:
                        filled = False
                clean_label = re.sub(r"\s*\*\s*", " ", label).strip()
                if clean_label.lower().startswith("press ctrl"):
                    continue
                detected.append({
                    "name": name,
                    "label": clean_label[:300],
                    "type": control_type,
                    "filled": filled,
                    "value_preview": matched_value if filled else "",
                })
        except Exception as exc:
            browser.close()
            raise HTTPException(status_code=502, detail=f"Could not open the form: {exc}") from exc
        try:
            preview_file = DATA_DIR / "form_preview.png"
            page.screenshot(path=str(preview_file), full_page=True)
        except Exception:
            preview_file = None
        browser.close()

    filled_count = sum(1 for field in detected if field["filled"])
    session_id = str(uuid.uuid4())
    missing_fields = [field["label"] for field in detected if not field["filled"]]
    result = {
        "status": "detected",
        "mode": "playwright",
        "submitted": False,
        "session_id": session_id,
        "title": title,
        "http_status": http_status,
        "filled_count": filled_count,
        "filled_fields": [
            {"label": field["label"], "value": field["value_preview"]}
            for field in detected if field["filled"]
        ],
        "missing_fields": [
            field["label"] for field in detected if not field["filled"]
        ],
        "preview_url": "/api/v1/forms/preview.png" if preview_file else None,
        "requires_approval": True,
    }
    AUTOFILL_SESSIONS[session_id] = {
        "url": url,
        "title": title,
        "detected": detected,
        "missing_fields": missing_fields,
    }
    return result


@router.post("/forms/autofill")
async def autofill_form(request: AutofillRequest) -> dict[str, object]:
    parsed = urlparse(request.url)
    if parsed.scheme not in ("http", "https"):
        raise HTTPException(status_code=400, detail="Form URL must start with http:// or https://")
    return await asyncio.to_thread(_fill_google_form, request.url, _profile())


def _submit_google_form(session_id: str, manual_values: dict[str, str]) -> dict[str, object]:
    session = AUTOFILL_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Autofill session not found. Run preview again.")

    profile = _profile()
    url = str(session["url"])
    manual_values = {str(key).strip(): str(value).strip() for key, value in manual_values.items() if str(value).strip()}

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="Playwright is not installed.") from exc

    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Chromium is not available for submission.") from exc
        page = browser.new_page()
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(700)
            captcha = page.locator('iframe[src*="recaptcha"], [class*="captcha"]').count()
            if captcha:
                browser.close()
                return {
                    "status": "paused",
                    "submitted": False,
                    "reason": "CAPTCHA or manual authentication is required.",
                }

            controls = page.locator(
                'input:not([type=hidden]):not([type=submit]):not([type=button]), '
                'textarea, select, [role="textbox"], [role="combobox"]'
            )
            count = controls.count()
            filled_manual: list[str] = []
            filled_profile: list[str] = []
            for index in range(count):
                control = controls.nth(index)
                control_type = (control.get_attribute("type") or "text").lower()
                name = control.get_attribute("name") or control.get_attribute("aria-label") or f"field_{index}"
                label = control.get_attribute("aria-label") or ""
                labelled_by = control.get_attribute("aria-labelledby")
                if labelled_by:
                    try:
                        label = " ".join(
                            page.locator(f'[id="{item.strip()}"]').inner_text(timeout=500)
                            for item in labelled_by.split()
                            if page.locator(f'[id="{item.strip()}"]').count()
                        )
                    except Exception:
                        pass
                if not label:
                    try:
                        label = control.evaluate(
                            """el => {
                              let node = el.closest('[role="listitem"]') || el.closest('.Qr7Oae') ||
                                         el.closest('[jscontroller]') || el.parentElement;
                              for (let i = 0; i < 5 && node; i++) {
                                const text = (node.innerText || '').replace(/\\s+/g, ' ').trim();
                                if (text && text.length > 3 && text.length < 500) return text;
                                node = node.parentElement;
                              }
                              return '';
                            }"""
                        )
                    except Exception:
                        label = name
                clean_label = re.sub(r"\s*\*\s*", " ", label).strip()
                lower = f"{name} {clean_label}".lower()

                value = ""
                for manual_label, manual_value in manual_values.items():
                    if manual_label.lower() in lower or lower in manual_label.lower():
                        value = manual_value
                        break
                if not value:
                    if re.search(r"\blinkedin\b", lower):
                        value = profile.get("linkedin", "")
                    elif re.search(r"\broll\b|\benrollment\b|\bregistration\b", lower):
                        value = profile.get("roll_number", "")
                    elif re.search(r"\bemail\b|\be-mail\b", lower):
                        value = profile.get("email", "")
                    elif re.search(r"\bmobile\b|\bphone\b|\bcontact\b", lower):
                        value = profile.get("phone", "")
                    elif re.search(r"\bname\b", lower):
                        value = profile.get("full_name", "")
                    elif re.search(r"\bcourse\b", lower):
                        value = profile.get("course", "")
                    elif re.search(r"\bdepartment\b|\bbranch\b", lower):
                        value = profile.get("department", "")
                    elif re.search(r"\bsemester\b", lower):
                        value = profile.get("semester", "")
                    elif re.search(r"\baddress\b", lower):
                        value = profile.get("address", "")
                    elif re.search(r"\bdate of birth\b|\bdob\b", lower):
                        value = profile.get("date_of_birth", "")

                if value and control_type not in ("hidden", "submit", "button", "file"):
                    try:
                        control.fill(value)
                        if any(manual_label.lower() in lower for manual_label in manual_values):
                            filled_manual.append(clean_label)
                        else:
                            filled_profile.append(clean_label)
                    except Exception:
                        pass

            submit = page.get_by_text("Submit", exact=True)
            if submit.count() == 0:
                submit = page.locator('div[role="button"]:has-text("Submit"), button:has-text("Submit")')
            if submit.count() == 0:
                browser.close()
                return {
                    "status": "paused",
                    "submitted": False,
                    "reason": "No Submit button was found. The form was not submitted.",
                }

            before_url = page.url
            submit.first.click(timeout=10000)
            page.wait_for_timeout(1800)
            after_url = page.url
            submitted = after_url != before_url or "submitted" in (page.locator("body").inner_text(timeout=3000).lower())
            confirmation = ""
            if submitted:
                confirmation = page.locator("body").inner_text(timeout=3000)[:500]
            browser.close()
            return {
                "status": "submitted" if submitted else "paused",
                "submitted": submitted,
                "title": session["title"],
                "filled_profile_fields": filled_profile,
                "filled_manual_fields": filled_manual,
                "confirmation_preview": confirmation,
                "reason": "" if submitted else "Submission could not be confirmed. The form was not reported as submitted.",
            }
        except Exception as exc:
            browser.close()
            raise HTTPException(status_code=502, detail=f"Could not submit the form safely: {exc}") from exc


@router.post("/forms/submit")
async def submit_autofilled_form(request: AutofillSubmitRequest) -> dict[str, object]:
    return await asyncio.to_thread(
        _submit_google_form,
        request.session_id,
        request.manual_values,
    )


@router.get("/forms/preview.png")
async def form_preview() -> FileResponse:
    preview_file = DATA_DIR / "form_preview.png"
    if not preview_file.exists():
        raise HTTPException(status_code=404, detail="No form preview is available.")
    return FileResponse(preview_file, media_type="image/png")
