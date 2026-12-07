import argparse
import asyncio
import logging
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.panel import Panel
from rich import box

from core.browser import BrowserEngine
from core.extractor import LinkedInExtractor
from core.cleaner import clean_data, save_to_database, export_to_csv
from database.models import Lead, get_db

# إعداد وحدة التحكم
console = Console()

# إعداد التسجيل ليعمل مع Rich
class RichHandler(logging.Handler):
    def __init__(self, console_obj):
        super().__init__(level=logging.INFO)
        self.console = console_obj
    
    def emit(self, record):
        try:
            msg = self.format(record)
            style = "bold red" if record.levelno >= logging.ERROR else \
                    "bold yellow" if record.levelno >= logging.WARNING else \
                    "green"
            self.console.print(msg, style=style)
        except Exception:
            self.handleError(record)

rich_handler = RichHandler(console)
rich_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
logging.getLogger().addHandler(rich_handler)
logging.getLogger().setLevel(logging.INFO)

logger = logging.getLogger(__name__)

def display_leads():
    """يعرض العملاء المحتملين من قاعدة البيانات في جدول ملون"""
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        leads = db.query(Lead).all()
        
        if not leads:
            panel = Panel("[yellow]لا توجد بيانات في قاعدة البيانات حتى الآن[/yellow]")
            console.print(panel, justify="center")
            console.print(Panel("📊 النتائج", style="bold magenta"))
            return
        
        table = Table(title="العملاء المحتملون", box=box.ROUNDED, show_header=True, header_style="bold magenta")
        
        # إضافة الأعمدة
        table.add_column("الاسم", justify="right", style="cyan", no_wrap=False)
        table.add_column("الوظيفة", justify="right", style="green")
        table.add_column("الشركة", justify="right", style="yellow")
        table.add_column("الموقع", justify="right", style="blue")
        table.add_column("البريد الإلكتروني", justify="right", style="white")
        table.add_column("الرابط", justify="right", style="link")
        
        # إضافة الصفوف
        for lead in leads:
            email_display = lead.email if lead.email and lead.email != "N/A" else "[dim]غير متوفر[/dim]"
            table.add_row(
                lead.name or "N/A",
                lead.title or "N/A",
                lead.company or "N/A",
                lead.location or "N/A",
                email_display,
                lead.url
            )
        
        console.print(table)
        console.print(f"\n[bold green]✓ إجمالي السجلات: {len(leads)}[/bold green]")
        
    finally:
        db.close()
        next(db_gen, None)

async def run_cli_extraction(keywords, location, industry, title):
    """يدير دورة الاستخراج من CLI مع شريط تقدم ملون"""
    
    console.print(Panel.fit(
        f"[bold blue]بدء استخراج البيانات لـ: {keywords}[/bold blue]\n"
        f"[dim]الموقع: {location or 'الكل'} | الصناعة: {industry or 'الكل'} | الوظيفة: {title or 'الكل'}[/dim]",
        box=box.DOUBLE,
        border_style="blue"
    ))
    
    browser = BrowserEngine()
    
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(bar_width=40),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=console,
            expand=True
        ) as progress:
            
            # المهمة الرئيسية
            main_task = progress.add_task("جاري البدء...", total=100)
            
            # بدء المتصفح
            progress.update(main_task, description="🌐 جاري بدء المتصفح...", advance=10)
            if not await browser.start():
                raise Exception("فشل بدء المتصفح")
            
            # تسجيل الدخول
            progress.update(main_task, description="🔐 جاري التحقق من تسجيل الدخول...", advance=20)
            if not await browser.ensure_logged_in():
                raise Exception("فشل تسجيل الدخول إلى LinkedIn")
            
            extractor = LinkedInExtractor(browser)
            
            # البحث
            progress.update(main_task, description=f"🔍 جاري البحث عن '{keywords}'...", advance=30)
            links = await extractor.search_and_extract_links(keywords, location, industry, title)
            
            if not links:
                raise Exception("لم يتم العثور على أي نتائج")
            
            console.print(f"\n[bold green]✓ تم العثور على {len(links)} ملف شخصي[/bold green]")
            
            # استخراج البيانات
            progress.update(main_task, description=f"📥 جاري استخراج البيانات من {len(links)} ملف...", advance=40)
            raw_profiles_data = []
            
            for i, link in enumerate(links):
                progress.update(main_task, completed=40 + int((i / len(links)) * 40))
                profile_data = await extractor.extract_profile_data(link)
                raw_profiles_data.append(profile_data)
            
            # تنظيف البيانات
            progress.update(main_task, description="🧹 جاري تنظيف البيانات...", advance=85)
            cleaned_data = clean_data(raw_profiles_data)
            
            # حفظ البيانات
            progress.update(main_task, description="💾 جاري حفظ البيانات...", advance=90)
            save_to_database(cleaned_data)
            
            # اكتمل
            progress.update(main_task, description="✅ اكتملت العملية بنجاح!", completed=100)
        
        console.print(Panel(
            "[bold green]✓ اكتملت دورة الاستخراج بنجاح![/bold green]\n\n"
            f"📊 عدد السجلات المستخرجة: {len(cleaned_data)}\n"
            f"💾 تم الحفظ في قاعدة البيانات\n"
            f"📁 الموقع: data/leads.db",
            box=box.DOUBLE_EDGE,
            border_style="green"
        ))
        
    except Exception as e:
        console.print(Panel(
            f"[bold red]✗ فشلت عملية الاستخراج[/bold red]\n\n"
            f"السبب: {str(e)}",
            box=box.DOUBLE_EDGE,
            border_style="red"
        ))
        logger.error(f"فشل الاستخراج: {e}")
    
    finally:
        await browser.close()

def export_data():
    """تصدير البيانات إلى CSV"""
    success = export_to_csv("data/leads_export.csv")
    
    if success:
        console.print(Panel(
            "[bold green]✓ تم التصدير بنجاح![/bold green]\n\n"
            "📁 الملف: data/leads_export.csv",
            box=box.ROUNDED,
            border_style="green"
        ))
    else:
        console.print(Panel(
            "[bold red]✗ فشل التصدير[/bold red]\n\n"
            "تأكد من وجود بيانات في قاعدة البيانات",
            box=box.ROUNDED,
            border_style="red"
        ))

def main():
    parser = argparse.ArgumentParser(
        description='🎯 أداة استخراج العملاء المحتملين من LinkedIn',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
أمثلة الاستخدام:
  python -m cli.terminal --action search --keywords "مهندس برمجيات" --location "الرياض"
  python -m cli.terminal --action view
  python -m cli.terminal --action export
        """
    )
    
    parser.add_argument(
        '--action',
        choices=['search', 'view', 'export'],
        required=True,
        help='الإجراء المطلوب: search (بحث), view (عرض), export (تصدير)'
    )
    
    parser.add_argument('--keywords', type=str, help='الكلمات المفتاحية للبحث')
    parser.add_argument('--location', type=str, default='', help='الموقع الجغرافي')
    parser.add_argument('--industry', type=str, default='', help='الصناعة')
    parser.add_argument('--title', type=str, default='', help='المسمى الوظيفي')
    
    args = parser.parse_args()
    
    console.print("\n")
    
    if args.action == 'view':
        display_leads()
    elif args.action == 'export':
        export_data()
    elif args.action == 'search':
        if not args.keywords:
            console.print("[bold red]✗ خطأ: يجب تحديد '--keywords' للبحث[/bold red]")
            console.print("استخدم: python -m cli.terminal --action search --keywords \"كلمة بحث\"")
            return
        asyncio.run(run_cli_extraction(args.keywords, args.location, args.industry, args.title))

if __name__ == "__main__":
    main()
