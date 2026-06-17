from contextlib import asynccontextmanager

from pathlib import Path



from apscheduler.schedulers.background import BackgroundScheduler

from fastapi import Depends, FastAPI, HTTPException, Request

from fastapi.responses import HTMLResponse, RedirectResponse, Response

from fastapi.staticfiles import StaticFiles

from fastapi.templating import Jinja2Templates

from sqlalchemy.orm import Session

from starlette.middleware.sessions import SessionMiddleware



from app.admin.routes import router as admin_router

from app.api.v1.router import api_router

from app.core.config import settings

from app.core.labels import question_type_label

from app.db.session import SessionLocal, get_db

from app.models import SessionStatus, TestSession

from app.services.certificate_service import generate_certificate_pdf

from app.services.protocol_service import generate_protocol_pdf

from app.services.file_storage import uploads_root

from app.services.reminder_service import process_reminders

from app.services.result_service import build_session_result



BASE_DIR = Path(__file__).parent

scheduler = BackgroundScheduler()





def _run_reminders() -> None:

    db = SessionLocal()

    try:

        process_reminders(db)

    finally:

        db.close()





@asynccontextmanager

async def lifespan(app: FastAPI):

    uploads_root()

    if settings.REMINDER_ENABLED:

        scheduler.add_job(_run_reminders, "interval", hours=1, id="reminders", replace_existing=True)

        scheduler.start()

    yield

    if scheduler.running:

        scheduler.shutdown(wait=False)





app = FastAPI(

    title="AuditTest API",

    description="Платформа проверки знаний и аудита для организаций",

    version="3.0.0",

    lifespan=lifespan,

)



app.add_middleware(SessionMiddleware, secret_key=settings.SESSION_SECRET)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")



templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))



app.include_router(api_router, prefix="/api/v1")

app.include_router(admin_router)





@app.get("/", include_in_schema=False)

def root() -> RedirectResponse:

    return RedirectResponse(url="/admin")





@app.get("/test/{access_token}", response_class=HTMLResponse, include_in_schema=False)

def test_page(request: Request, access_token: str) -> HTMLResponse:

    return templates.TemplateResponse(

        request=request,

        name="test.html",

        context={"access_token": access_token},

    )





@app.get("/result/{access_token}", response_class=HTMLResponse, include_in_schema=False)

def result_page(request: Request, access_token: str, db: Session = Depends(get_db)) -> HTMLResponse:

    session = db.query(TestSession).filter(TestSession.access_token == access_token).first()

    if session is None:

        raise HTTPException(status_code=404, detail="Not found")

    try:

        data = build_session_result(db, session)

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return templates.TemplateResponse(

        request=request,

        name="result.html",

        context={

            "access_token": access_token,

            "result": data,

            "question_type_label": question_type_label,

        },

    )





@app.get("/certificates/{access_token}.pdf", include_in_schema=False)

def certificate_pdf(access_token: str, db: Session = Depends(get_db)) -> Response:

    session = (

        db.query(TestSession)

        .filter(TestSession.access_token == access_token)

        .first()

    )

    if session is None or session.status != SessionStatus.FINISHED or session.result is None:

        raise HTTPException(status_code=404, detail="Certificate not available")

    if not session.result.passed:

        raise HTTPException(status_code=400, detail="Test not passed")

    pdf = generate_certificate_pdf(db, session)

    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f"inline; filename=certificate_{session.id}.pdf"})




@app.get("/protocols/{access_token}.pdf", include_in_schema=False)
def protocol_pdf(access_token: str, db: Session = Depends(get_db)) -> Response:
    session = db.query(TestSession).filter(TestSession.access_token == access_token).first()
    if session is None:
        raise HTTPException(status_code=404, detail="Protocol not available")
    try:
        pdf = generate_protocol_pdf(db, session)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename=protocol_{session.id}.pdf"},
    )





@app.get("/health", tags=["health"])

def health() -> dict[str, str]:

    return {"status": "ok"}

