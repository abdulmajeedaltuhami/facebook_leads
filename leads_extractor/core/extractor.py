import asyncio
import re
import logging
from .browser import BrowserEngine
from config import MAX_PROFILES_TO_EXTRACT

logger = logging.getLogger(__name__)

class LinkedInExtractor:
    """مستخرج البيانات من LinkedIn"""
    
    def __init__(self, browser_engine: BrowserEngine):
        self.browser = browser_engine
        self.page = browser_engine.page

    async def search_and_extract_links(self, keywords, location="", industry="", title=""):
        """يبحث على LinkedIn ويستخرج روابط الملفات الشخصية"""
        links = []
        try:
            # بناء جملة البحث
            search_query = f"{keywords}"
            if location:
                search_query += f" {location}"
            if industry:
                search_query += f" {industry}"
            if title:
                search_query += f" {title}"
            
            logger.info(f"جاري البحث عن: {search_query}")
            
            # الانتقال لصفحة البحث
            encoded_query = search_query.replace(' ', '%20')
            await self.page.goto(
                f"https://www.linkedin.com/search/results/people/?keywords={encoded_query}&origin=GLOBAL_SEARCH_HEADER",
                wait_until="networkidle"
            )
            await asyncio.sleep(3)  # انتظار تحميل النتائج
            
            # التمرير لأسفل لتحميل المزيد من النتائج
            logger.info("جاري التمرير لتحميل المزيد من النتائج...")
            last_height = await self.page.evaluate("document.body.scrollHeight")
            scroll_attempts = 0
            max_scroll_attempts = 5
            
            while scroll_attempts < max_scroll_attempts:
                await self.page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
                await self.page.wait_for_timeout(2000)
                new_height = await self.page.evaluate("document.body.scrollHeight")
                
                if new_height == last_height:
                    break
                    
                last_height = new_height
                scroll_attempts += 1
            
            # استخراج الروابط
            logger.info("جاري استخراج الروابط...")
            link_elements = await self.page.locator('a[href^="/in/"]').all()
            
            for element in link_elements:
                try:
                    href = await element.get_attribute('href')
                    if href and 'ghost' not in href.lower():
                        full_url = f"https://www.linkedin.com{href.split('?')[0]}"
                        if full_url not in links:
                            links.append(full_url)
                except Exception as e:
                    logger.warning(f"خطأ في استخراج رابط: {e}")
            
            # تحديد العدد الأقصى
            if len(links) > MAX_PROFILES_TO_EXTRACT:
                links = links[:MAX_PROFILES_TO_EXTRACT]
            
            logger.info(f"✓ تم استخراج {len(links)} رابط ملف شخصي")
            
        except Exception as e:
            logger.error(f"✗ خطأ أثناء استخراج الروابط: {e}")
        
        return links

    async def extract_profile_data(self, profile_url):
        """يزور ملفًا شخصيًا ويستخرج البيانات منه"""
        data = {"url": profile_url}
        try:
            logger.info(f"جاري زيارة: {profile_url}")
            await self.page.goto(profile_url, wait_until="networkidle")
            await asyncio.sleep(2)
            
            # استخراج الاسم
            try:
                name_selectors = [
                    '.pv-text-details__full-name',
                    '.text-heading-xlarge',
                    'h1'
                ]
                for selector in name_selectors:
                    name_element = self.page.locator(selector).first
                    if await name_element.count() > 0:
                        data['name'] = (await name_element.text_content()).strip()
                        break
                else:
                    data['name'] = "N/A"
            except:
                data['name'] = "N/A"
            
            # استخراج المسمى الوظيفي
            try:
                title_selectors = [
                    '.pv-text-details__occupation-title',
                    '.text-body-medium',
                    'div[class*="headline"]'
                ]
                for selector in title_selectors:
                    title_element = self.page.locator(selector).first
                    if await title_element.count() > 0:
                        data['title'] = (await title_element.text_content()).strip()
                        break
                else:
                    data['title'] = "N/A"
            except:
                data['title'] = "N/A"
            
            # استخراج الشركة
            try:
                company_selectors = [
                    'span[class*="entity-result__secondary-subtitle"]',
                    'div[data-view-name="profile-component-entity"] span[aria-hidden="true"]',
                    'a[href*="/company/"]'
                ]
                for selector in company_selectors:
                    company_element = self.page.locator(selector).first
                    if await company_element.count() > 0:
                        data['company'] = (await company_element.text_content()).strip()
                        break
                else:
                    data['company'] = "N/A"
            except:
                data['company'] = "N/A"
            
            # استخراج الموقع
            try:
                location_selectors = [
                    '.pv-text-details__location',
                    'span[class*="location"]'
                ]
                for selector in location_selectors:
                    location_element = self.page.locator(selector).first
                    if await location_element.count() > 0:
                        data['location'] = (await location_element.text_content()).strip()
                        break
                else:
                    data['location'] = "N/A"
            except:
                data['location'] = "N/A"
            
            # محاولة استخراج البريد الإلكتروني من محتوى الصفحة
            try:
                page_content = await self.page.content()
                email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
                emails = re.findall(email_pattern, page_content)
                # تصفيةemails غير المرغوب فيها
                valid_emails = [e for e in emails if not any(x in e.lower() for x in ['linkedin', 'example'])]
                data['email'] = valid_emails[0] if valid_emails else "N/A"
            except:
                data['email'] = "N/A"
            
            logger.info(f"✓ تم استخراج البيانات من {profile_url}")
            
        except Exception as e:
            logger.error(f"✗ خطأ أثناء استخراج البيانات من {profile_url}: {e}")
            data['error'] = str(e)
        
        return data
