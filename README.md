# رقميات تكنولوجي

## التشغيل على جهازك
    pip install -r requirements.txt
    python app.py
ثم افتح http://127.0.0.1:5000 وادخل باسم `admin@raqmiyat.local`.

## GitHub
أنشئ مستودعاً خاصاً (Private)، ثم Add file > Upload files وارفع محتويات المجلد.
لا ترفع ملفات كلمات السر أو قاعدة البيانات.

## قاعدة البيانات
SQLite المدمجة مع بايثون. لا تحتاج أي تسجيل أو إعداد.

## الاستضافة على PythonAnywhere (مجانية وتحفظ الملف)
1. أنشئ حساباً، وافتح Bash console:

       git clone رابط_المستودع raqmiyat
       pip install --user -r raqmiyat/requirements.txt

   المستودع الخاص يطلب اسم المستخدم و Personal access token من GitHub.
2. Web > Add a new web app > Manual configuration.
3. افتح ملف WSGI من صفحة Web واستبدل محتواه بالتالي (غيّر USERNAME والقيمة):

       import os, sys
       sys.path.insert(0, "/home/USERNAME/raqmiyat")
       os.environ["SECRET_KEY"] = "نص_عشوائي_طويل"
       from app import app as application

4. اضغط Reload. ادخل مرة كل شهر لتجديد الموقع المجاني.

النسخ الاحتياطي: نزّل instance/raqmiyat.db من صفحة Files.

## Render
الخطة المجانية تمسح ملف SQLite عند إعادة التشغيل أو النشر أو الخمول.
لا تستخدمها مع بيانات حقيقية إلا بخطة مدفوعة مع Persistent Disk.

## الإكسل
ورقتان باسم `شاشات` و `لزقات`. كل سطر: الموديل ثم بدائله في الأعمدة التالية، وعمود `ملاحظات` اختياري.
البحث عن أي موديل في السطر يعرض الباقي. أدخل فقط ما تأكدت أنه يركب 100%.
اكتب الاسم كاملاً (Samsung A12 وليس A12 فقط).
