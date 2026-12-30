<div dir="rtl" align="right">

# Mercato — التجارة الإلكترونية


![مخطط آلية عمل Mercato](docs/portfolio-cover.svg)


**الحلول الرقمية 9 | هندسة تطبيقات الويب**

[النسخة الإنجليزية](README.md) · [تحميل الشفرة المصدرية](https://github.com/shakaleita/Mercato-E-Commerce-Platform/archive/refs/heads/main.zip) · [نتائج الاختبارات](https://github.com/shakaleita/Mercato-E-Commerce-Platform/actions)

## القيمة العملية

إدارة المنتجات والطلبات والتحقق من المخزون عند إتمام الطلب وإلغائه. يتيح المشروع استكشاف الواجهة البرمجية، وتدفق البيانات، ومنطق العمل في نموذج محلي متكامل.

## البنية التقنية

React · FastAPI · Python · SQLite

## التشغيل والتجربة

ثبّت Python وNode.js وفق المتطلبات في [دليل التشغيل](README.md#run-locally). اتبع خطوات إعداد المصادقة وتشغيل الخادم والواجهة الأمامية في طرفيتين منفصلتين. استخدم بيانات اصطناعية، ولا تشارك مفاتيح الوصول أو سجلات الجلسات.

## مختبر استعادة قواعد البيانات

أوقف التطبيق وجميع عمليات الكتابة قبل التحقق من ملف SQLite محلي موثوق. لا تحذف ملفات WAL أو SHM أو ملفات السجل. لا تستبدل قاعدة البيانات النشطة بنتيجة الفحص.

</div>

```bash
python tools/sqlite_recovery.py self-test
python tools/sqlite_recovery.py verify /path/to/database.sqlite
python tools/sqlite_recovery.py snapshot /path/to/database.sqlite /path/to/new-backup.sqlite
```

<div dir="rtl" align="right">

## حالة المشروع وأمان الاستخدام

نموذج تطوير محلي، وليس خدمة إنتاجية متعددة المستأجرين أو منتجاً معتمداً. راجع إعداد المصادقة وحدود الصلاحيات والاختبارات قبل أي نشر. احتفظ بنسخ البيانات في مكان خاص، ولا تستخدم بيانات حقيقية. فحص SQLite وبصمة النسخة لا يضمنان استعادة التطبيق كاملاً.

هذا دليل عربي مستقل؛ واجهة التطبيق لم تُعرّب بالكامل. يضم الدليل الإنجليزي تفاصيل الإعداد والاختبارات والترخيص. 

[معرض الحلول الرقمية 9](https://digitalsolution9.com/)

</div>
