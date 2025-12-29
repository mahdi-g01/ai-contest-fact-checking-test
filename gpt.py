import tkinter as tk
from tkinter import messagebox, scrolledtext
import requests
import json

# -----------------------------
# DuckDuckGo News Fetch
# -----------------------------
def fetch_duckduckgo_news(query, max_results=3):
    url = "https://duckduckgo.com/news.js"
    params = {
        "q": query,
        "kl": "us-en"
    }

    try:
        r = requests.get(url, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()

        articles = []
        for item in data.get("results", [])[:max_results]:
            articles.append({
                "title": item.get("title"),
                "excerpt": item.get("excerpt"),
                "url": item.get("url"),
                "source": item.get("source")
            })

        return articles

    except Exception as e:
        return [{"error": str(e)}]


# -----------------------------
# Send to LM Studio (OpenAI compatible)
# -----------------------------
def analyze_with_llm(user_query, news_items):
    url = "http://127.0.0.1:1234/v1/chat/completions"

    news_text = ""
    for i, n in enumerate(news_items, 1):
        news_text += f"""
خبر {i}:
عنوان: {n.get('title')}
منبع: {n.get('source')}
خلاصه: {n.get('excerpt')}
لینک: {n.get('url')}
"""

    prompt = f"""
کاربر این جمله را مطرح کرده است:
"{user_query}"

اخبار مرتبط:
{news_text}

وظایف:
1- یک خلاصه‌ی منسجم از اخبار بالا ارائه بده
2- بررسی کن آیا ادعای یا سوال کاربر بر اساس این اخبار درست است یا خیر
3- نتیجه نهایی را به صورت واضح اعلام کن (درست / نادرست / نیاز به اطلاعات بیشتر)
"""

    payload = {
        "model": "local-model",
        "messages": [
            {"role": "system", "content": "تو یک تحلیلگر اخبار دقیق و بی‌طرف هستی."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3
    }

    try:
        r = requests.post(url, json=payload, timeout=60)
        r.raise_for_status()
        result = r.json()
        return result["choices"][0]["message"]["content"]

    except Exception as e:
        return f"خطا در ارتباط با مدل زبانی:\n{e}"


# -----------------------------
# UI Logic
# -----------------------------
def run_process():
    user_text = entry.get().strip()
    if not user_text:
        messagebox.showwarning("خطا", "لطفاً یک جمله وارد کنید")
        return

    output.delete("1.0", tk.END)
    output.insert(tk.END, "در حال دریافت اخبار...\n\n")

    news = fetch_duckduckgo_news(user_text)

    output.insert(tk.END, "اخبار دریافت شد. در حال تحلیل با مدل زبانی...\n\n")

    analysis = analyze_with_llm(user_text, news)
    output.insert(tk.END, analysis)


# -----------------------------
# Tkinter UI
# -----------------------------
root = tk.Tk()
root.title("تحلیل خبر با DuckDuckGo و LLM")
root.geometry("700x500")

tk.Label(root, text="جمله یا ادعای کاربر:", font=("Segoe UI", 10)).pack(pady=5)

entry = tk.Entry(root, font=("Segoe UI", 11))
entry.pack(fill="x", padx=10)

tk.Button(
    root,
    text="تحلیل",
    font=("Segoe UI", 10, "bold"),
    command=run_process
).pack(pady=10)

output = scrolledtext.ScrolledText(
    root,
    wrap=tk.WORD,
    font=("Segoe UI", 10)
)
output.pack(expand=True, fill="both", padx=10, pady=10)

root.mainloop()
