import tkinter as tk
from tkinter import scrolledtext, messagebox, ttk
import threading
import requests
import json
from duckduckgo_search import DDGS

# تنظیمات API لوکال (LM Studio)
LM_STUDIO_URL = "http://127.0.0.1:1234/v1/chat/completions"
HEADERS = {"Content-Type": "application/json"}

def search_news(query, max_results=3):
    """جستجوی 3 خبر مرتبط با query با استفاده از duckduckgo-search"""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.news(keywords=query, max_results=max_results))
        return results  # لیستی از دیکشنری‌ها: {'title', 'body', 'url', 'date'}
    except Exception as e:
        return [{"title": "خطا در جستجو", "body": f"خطا: {str(e)}", "url": "", "date": ""}]

def summarize_and_verify(news_list, user_query):
    """ارسال اخبار به مدل لوکال برای خلاصه‌سازی و اعتبارسنجی"""
    if not news_list or all(not item.get("body") for item in news_list):
        return "هیچ خبری یافت نشد برای تحلیل."

    # ترکیب اخبار به صورت متنی
    news_text = "\n\n---\n".join(
        f"**تاریخ**: {item.get('date', 'نامشخص')}\n**عنوان**: {item['title']}\n**متن**: {item.get('body', '')[:500]}..."
        for item in news_list
        if item.get("title")
    )

    prompt = f"""شما یک دستیار تحلیل‌گر خبری هستید. کاربر این سؤال یا ادعا را مطرح کرده است:
"{user_query}"

سه خبر مرتبط اخیر به شرح زیر جمع‌آوری شده‌اند:

{news_text}

لطفاً:
1. یک خلاصهٔ بسیار کوتاه (حداکثر ۳ جمله) از محتوای این اخبار ارائه دهید.
2. سپس بررسی کنید که آیا ادعای/سؤال کاربر با این اخبار همخوانی دارد یا خیر.
3. پاسخ را به فارسی و با ساختار زیر بنویسید:

خلاصه:
...

ارزیابی صحت:
... (مثلاً: «ادعای کاربر با منابع موجود همخوانی دارد» یا «هیچ شواهدی برای ادعای کاربر یافت نشد» یا «ادعای کاربر نیاز به بررسی بیشتر دارد»)

منابع:
- [عنوان خبر ۱](url1)
- [عنوان خبر ۲](url2)
- [عنوان خبر ۳](url3)
"""

    payload = {
        "model": "local-model",  # LM Studio این فیلد را نادیده می‌گیرد، ولی برای سازگاری می‌گذاریم
        "messages": [
            {"role": "system", "content": "شما یک تحلیلگر خبری دقیق و بی‌طرف هستید."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3,
        "max_tokens": 1000
    }

    try:
        response = requests.post(LM_STUDIO_URL, headers=HEADERS, json=payload, timeout=120)
        if response.status_code == 200:
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()
        else:
            return f"خطا در ارتباط با مدل لوکال: {response.status_code} - {response.text}"
    except Exception as e:
        return f"خطایی در ارتباط با مدل لوکال رخ داد: {str(e)}"

def on_submit():
    query = entry.get().strip()
    if not query:
        messagebox.showwarning("هشدار", "لطفاً یک جمله یا سؤال وارد کنید.")
        return

    # غیرفعال کردن دکمه و نمایش پیام در حال پردازش
    submit_btn.config(state="disabled")
    result_text.delete(1.0, tk.END)
    result_text.insert(tk.END, "در حال جستجوی اخبار...\n")
    root.update()

    # اجرای پردازش در ترد جداگانه تا رابط کاربری فریز نشود
    def background_task():
        try:
            # مرحله ۱: جستجوی اخبار
            news = search_news(query, max_results=3)
            result_text.delete(1.0, tk.END)
            result_text.insert(tk.END, f"✅ {len(news)} خبر مرتبط یافت شد. در حال تحلیل...\n")
            root.update()

            # مرحله ۲: ارسال به مدل لوکال
            summary = summarize_and_verify(news, query)

            # مرحله ۳: نمایش نتیجه
            result_text.delete(1.0, tk.END)
            result_text.insert(tk.END, summary)
        except Exception as e:
            result_text.delete(1.0, tk.END)
            result_text.insert(tk.END, f"خطای غیرمنتظره: {str(e)}")
        finally:
            submit_btn.config(state="normal")

    threading.Thread(target=background_task, daemon=True).start()

# ------------------ ساخت رابط کاربری ------------------
root = tk.Tk()
root.title("🔍 بررسی صحت اخبار با کمک هوش مصنوعی لوکال")
root.geometry("900x600")
root.resizable(True, True)

# فونت فارسی (در صورت پشتیبانی سیستم)
# font = ("Vazir", 11) if "Vazir" in tk.font.families() else ("Tahoma", 10)
font = ("Tahoma", 10)

# برچسب و ورودی
tk.Label(root, text="📌 جمله، خبر یا سؤال خود را وارد کنید:", font=font).pack(pady=(10, 5))
entry = tk.Entry(root, width=80, font=font)
entry.pack(pady=5, padx=20)
entry.focus()

# دکمه ارسال
submit_btn = tk.Button(root, text="🔍 جستجو و تحلیل", command=on_submit, font=font, bg="#4CAF50", fg="white")
submit_btn.pack(pady=10)

# ناحیه نمایش نتایج
tk.Label(root, text="📊 نتایج تحلیل:", font=font).pack(pady=(10, 5))
result_text = scrolledtext.ScrolledText(root, wrap=tk.WORD, width=100, height=25, font=("Consolas", 10))
result_text.pack(padx=20, pady=10, fill=tk.BOTH, expand=True)

# اضافه کردن پاورقی
ttk.Separator(root).pack(fill="x", pady=5)
footer = tk.Label(root, text="با استفاده از DuckDuckGo و مدل لوکال در LM Studio (http://127.0.0.1:1234)", font=("Arial", 8), fg="gray")
footer.pack(side="bottom", pady=5)

# اجرای حلقه اصلی
root.mainloop()