import re
import logging
import pandas as pd
from database.models import Lead, get_db

logger = logging.getLogger(__name__)

def clean_data(raw_data_list):
    """ينظف قائمة البيانات الخام"""
    cleaned_data = []
    
    for raw_data in raw_data_list:
        # تنظيف الاسم
        if 'name' in raw_data and raw_data['name']:
            raw_data['name'] = raw_data['name'].strip().title()
        
        # تنظيف وتنسيق البريد الإلكتروني
        if 'email' in raw_data and raw_data['email'] and raw_data['email'] != "N/A":
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if not re.match(email_pattern, raw_data['email']):
                raw_data['email'] = "N/A"
        
        # تنظيف الحقول الأخرى
        for field in ['title', 'company', 'location']:
            if field in raw_data and raw_data[field]:
                raw_data[field] = raw_data[field].strip()
            else:
                raw_data[field] = "N/A"
        
        cleaned_data.append(raw_data)
    
    logger.info(f"✓ تم تنظيف {len(cleaned_data)} سجل")
    return cleaned_data

def save_to_database(cleaned_data_list):
    """يحفظ البيانات النظيفة في قاعدة البيانات"""
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        saved_count = 0
        duplicate_count = 0
        
        for data in cleaned_data_list:
            # التحقق من التكرار باستخدام URL
            existing_lead = db.query(Lead).filter(Lead.url == data['url']).first()
            
            if not existing_lead:
                lead = Lead(
                    url=data.get('url'),
                    name=data.get('name'),
                    title=data.get('title'),
                    company=data.get('company'),
                    location=data.get('location'),
                    email=data.get('email')
                )
                db.add(lead)
                saved_count += 1
            else:
                duplicate_count += 1
                logger.info(f"⊘ تم تجاهل التكرار لـ {data['url']}")
        
        db.commit()
        logger.info(f"✓ تم حفظ {saved_count} سجل جديد في قاعدة البيانات")
        if duplicate_count > 0:
            logger.info(f"⊘ تم تجاهل {duplicate_count} سجل مكرر")
            
    except Exception as e:
        db.rollback()
        logger.error(f"✗ خطأ أثناء حفظ البيانات: {e}")
        raise
    finally:
        db.close()
        next(db_gen, None)

def export_to_csv(filename="leads_export.csv"):
    """تصدير البيانات إلى ملف CSV"""
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        leads = db.query(Lead).all()
        
        if not leads:
            logger.warning("لا توجد بيانات لتصديرها")
            return False
        
        # تحويل البيانات إلى DataFrame
        data = [{
            'الاسم': lead.name,
            'الوظيفة': lead.title,
            'الشركة': lead.company,
            'الموقع': lead.location,
            'البريد الإلكتروني': lead.email,
            'الرابط': lead.url
        } for lead in leads]
        
        df = pd.DataFrame(data)
        df.to_csv(filename, index=False, encoding='utf-8-sig')
        
        logger.info(f"✓ تم تصدير {len(leads)} سجل إلى {filename}")
        return True
        
    except Exception as e:
        logger.error(f"✗ خطأ أثناء التصدير: {e}")
        return False
    finally:
        db.close()
        next(db_gen, None)
