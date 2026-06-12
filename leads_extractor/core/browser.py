import asyncio
import logging
from playwright.async_api import async_playwright, TimeoutError
from config import BROWSER_TIMEOUT, HEADLESS_MODE, DATA_DIR, LINKEDIN_EMAIL, LINKEDIN_PASSWORD

logger = logging.getLogger(__name__)

class BrowserEngine:
    """محرك المتصفح لإدارة جلسات LinkedIn"""
    
    def __init__(self):
        self.browser = None
        self.context = None
        self.page = None
        self.cookies_file = DATA_DIR / "linkedin_cookies.json"

    async def start(self):
        """يبدأ المتصفح وينشئ سياق"""
        try:
            playwright = await async_playwright().start()
            
            # إعدادات المتصفح لمحاكاة المستخدم البشري
            self.browser = await playwright.chromium.launch(
                headless=HEADLESS_MODE,
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--no-sandbox',
                    '--disable-dev-shm-usage',
                ]
            )
            
            # محاولة تحميل الجلسة المحفوظة
            storage_state_path = str(self.cookies_file) if self.cookies_file.exists() else None
            
            self.context = await self.browser.new_context(
                storage_state=storage_state_path,
                viewport={"width": 1920, "height": 1080},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            
            self.page = await self.context.new_page()
            self.page.set_default_timeout(BROWSER_TIMEOUT)
            
            logger.info("✓ تم بدء المتصفح بنجاح")
            return True
            
        except Exception as e:
            logger.error(f"✗ خطأ في بدء المتصفح: {e}")
            return False

    async def ensure_logged_in(self):
        """يتحقق من تسجيل الدخول، ويسجل الدخول إذا لزم الأمر"""
        try:
            await self.page.goto("https://www.linkedin.com/login", wait_until="networkidle")
            await asyncio.sleep(2)
            
            # التحقق مما إذا كنا مسجلين بالفعل
            current_url = self.page.url
            if "feed" in current_url or "mynetwork" in current_url:
                logger.info("✓ الجلسة نشطة بالفعل")
                return True
            
            # محاولة تسجيل الدخول
            logger.info("جاري تسجيل الدخول إلى LinkedIn...")
            
            # ملء نموذج تسجيل الدخول
            await self.page.fill('input#username', LINKEDIN_EMAIL)
            await self.page.fill('input#password', LINKEDIN_PASSWORD)
            
            # النقر على زر تسجيل الدخول
            await self.page.click('button[type="submit"]')
            
            # انتظار الانتقال لصفحة الخلاصة أو ظهور أي خطأ
            try:
                await self.page.wait_for_url("https://www.linkedin.com/feed/**", timeout=30000)
                logger.info("✓ تم تسجيل الدخول بنجاح")
                
                # حفظ الجلسة للاستخدام المستقبلي
                await self.context.storage_state(path=str(self.cookies_file))
                logger.info("✓ تم حفظ الجلسة للاستخدام المستقبلي")
                return True
                
            except TimeoutError:
                # التحقق مما إذا كان هناك رسالة خطأ
                error_element = self.page.locator('.alert-error')
                if await error_element.count() > 0:
                    error_msg = await error_element.text_content()
                    logger.error(f"✗ خطأ في تسجيل الدخول: {error_msg}")
                    return False
                else:
                    logger.warning("⚠ مهلة تسجيل الدخول انتهت، لكن قد يكون ناجحًا")
                    return True
                    
        except Exception as e:
            logger.error(f"✗ فشل تسجيل الدخول: {e}")
            return False

    async def close(self):
        """يغلق المتصفح ويحفظ الموارد"""
        try:
            if self.browser:
                await self.browser.close()
                logger.info("✓ تم إغلاق المتصفح")
        except Exception as e:
            logger.error(f"✗ خطأ أثناء إغلاق المتصفح: {e}")
