import os
from pathlib import Path
from dotenv import load_dotenv

# تحميل متغيرات البيئة من ملف .env
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"

# التأكد من وجود المجلدات
DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

# بيانات اعتماد LinkedIn (من ملف .env أو متغيرات البيئة)
LINKEDIN_EMAIL = os.getenv("LINKEDIN_EMAIL", "")
LINKEDIN_PASSWORD = os.getenv("LINKEDIN_PASSWORD", "")

# إعدادات المتصفح
BROWSER_TIMEOUT = 60000  # 60 ثانية
HEADLESS_MODE = False  # True لتشغيل المتصفح مخفيًا، False لمشاهدته يعمل
MAX_PROFILES_TO_EXTRACT = 10  # الحد الأقصى للملفات الشخصية المستخرجة في كل دورة
