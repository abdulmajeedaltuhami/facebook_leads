from fastapi import FastAPI, Request, Form, BackgroundTasks
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import asyncio
import logging
import os
from pathlib import Path

from core.browser import BrowserEngine
from core.extractor import LinkedInExtractor
from core.cleaner import clean_data, save_to_database, export_to_csv
from database.models import Lead, get_db

# إعداد التطبيق
app = FastAPI(
    title="أداة استخراج العملاء المحتملين",
    description="أداة لاستخراج البيانات من LinkedIn و Facebook",
    version="1.0.0"
)

# إعداد القوالب والملفات الثابتة
BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")

# إعداد التسجيل
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
    handlers=[
        logging.FileHandler(BASE_DIR.parent / "logs" / "web_app.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# المتغير العام لتتبع حالة العملية
extraction_status = {"running": False, "message": "", "progress": 0}

# --- Routes ---

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """الصفحة الرئيسية"""
    db_gen = get_db()
    db = next(db_gen)
    try:
        leads = db.query(Lead).order_by(Lead.created_at.desc()).limit(100).all()
        total_count = db.query(Lead).count()
    finally:
        db.close()
        next(db_gen, None)
    
    return templates.TemplateResponse("index.html", {
        "request": request,
        "leads": leads,
        "total_count": total_count,
        "status": extraction_status
    })

@app.post("/trigger_search/")
async def trigger_search(
    background_tasks: BackgroundTasks,
    keywords: str = Form(...),
    location: str = Form(""),
    industry: str = Form(""),
    title: str = Form("")
):
    """بدء عملية البحث في الخلفية"""
    global extraction_status
    
    if extraction_status["running"]:
        return {"message": "⚠ هناك عملية جارية حاليًا، يرجى الانتظار"}
    
    extraction_status = {
        "running": True,
        "message": f"جاري بدء البحث عن '{keywords}'...",
        "progress": 0
    }
    
    background_tasks.add_task(run_extraction_pipeline, keywords, location, industry, title)
    
    return {"message": f"✓ بدأ البحث عن '{keywords}' في الخلفية"}

@app.get("/export/csv")
async def export_csv():
    """تصدير البيانات إلى CSV"""
    success = export_to_csv("data/leads_export.csv")
    if success:
        return RedirectResponse(url="/")
    else:
        return {"message": "✗ فشل التصدير"}

@app.get("/status")
async def get_status():
    """الحصول على حالة العملية الحالية"""
    return extraction_status

# --- Background Task ---

async def run_extraction_pipeline(keywords, location, industry, title):
    """وظيفة تُنفذ في الخلفية لتشغيل دورة الاستخراج"""
    global extraction_status
    
    logger.info(f"بدأ تشغيل دورة الاستخراج لـ {keywords}")
    browser = BrowserEngine()
    
    try:
        extraction_status["message"] = "جاري بدء المتصفح..."
        extraction_status["progress"] = 10
        
        # بدء المتصفح
        if not await browser.start():
            raise Exception("فشل بدء المتصفح")
        
        extraction_status["message"] = "جاري التحقق من تسجيل الدخول..."
        extraction_status["progress"] = 20
        
        # تسجيل الدخول
        if not await browser.ensure_logged_in():
            raise Exception("فشل تسجيل الدخول إلى LinkedIn")
        
        extractor = LinkedInExtractor(browser)
        
        extraction_status["message"] = f"جاري البحث عن '{keywords}'..."
        extraction_status["progress"] = 30
        
        # استخراج الروابط
        links = await extractor.search_and_extract_links(keywords, location, industry, title)
        
        if not links:
            raise Exception("لم يتم العثور على أي نتائج")
        
        extraction_status["message"] = f"جاري استخراج البيانات من {len(links)} ملف..."
        extraction_status["progress"] = 40
        
        # استخراج البيانات من كل ملف
        raw_profiles_data = []
        for i, link in enumerate(links):
            extraction_status["progress"] = 40 + int((i / len(links)) * 40)
            profile_data = await extractor.extract_profile_data(link)
            raw_profiles_data.append(profile_data)
        
        extraction_status["message"] = "جاري تنظيف البيانات..."
        extraction_status["progress"] = 85
        
        # تنظيف البيانات
        cleaned_data = clean_data(raw_profiles_data)
        
        extraction_status["message"] = "جاري حفظ البيانات..."
        extraction_status["progress"] = 90
        
        # حفظ البيانات
        save_to_database(cleaned_data)
        
        extraction_status["message"] = "✓ اكتملت العملية بنجاح!"
        extraction_status["progress"] = 100
        extraction_status["running"] = False
        
        logger.info("انتهت دورة الاستخراج بنجاح")
        
    except Exception as e:
        error_msg = f"✗ فشل دورة الاستخراج: {str(e)}"
        extraction_status = {
            "running": False,
            "message": error_msg,
            "progress": 0
        }
        logger.error(error_msg)
    
    finally:
        await browser.close()
