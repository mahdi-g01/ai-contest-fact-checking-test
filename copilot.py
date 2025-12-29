#!/usr/bin/env python3
# news_claim_checker.py
# نسخه: 2025-12-21
# توضیح: رابط گرافیکی برای گرفتن یک جمله، واکشی 3 خبر مرتبط از DuckDuckGo و ارسال به مدل محلی LM Studio برای خلاصه و اعتبارسنجی ادعا.

import os
import threading
import requests
import json
import re
import time
import traceback
import tkinter as tk
from tkinter import scrolledtext, messagebox

# ---------- تنظیمات ----------
LMSTUDIO_BASE = os.environ.get("LMSTUDIO_BASE", "http://127.0.0.1:1234")
LMSTUDIO_API_KEY = os.environ.get("LMSTUDIO_API_KEY", None)
LM_MODEL = os.environ.get("LM_MODEL", None)  # اختیاری: نام مدل محلی اگر لازم است
MAX_NEWS = 3
REQUEST_TIMEOUT = 60
# ------------------------------

def ddg_news_search(query, max_results=3):
    """
    تلاش می‌کند از DuckDuckGo Instant Answer API با ia=news نتایج خبر را بگیرد.
    خروجی: لیستی از دیکشنری‌ها با کلیدهای: title, url, snippet
    اگر نتیجه‌ای برگشت نداد، لیست خالی برمی‌گردد.
    """
    try:
        params = {
            "q": query,
            "format": "json",
            "no_redirect": 1,
            "no_html": 1,
            "skip_disambig": 1,
            "ia": "news"
        }
        resp = requests.get("https://api.duckduckgo.com/", params=params, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        j = resp.json()
        results = []

        def extract_from_item(item):
            # item ممکن است دارای 'Text' و 'FirstURL' باشد یا دارای 'Topics' لیست
            if isinstance(item, dict):
                if item.get("FirstURL") and item.get("Text"):
                    return {"title": item.get("Text"), "url": item.get("FirstURL"), "snippet": item.get("Text")}
                if "Topics" in item and isinstance(item["Topics"], list):
                    for t in item["Topics"]:
                        r = extract_from_item(t)
                        if r:
                            return r
            return None

        related = j.get("RelatedTopics", [])
        for it in related:
            if len(results) >= max_results:
                break
            r = extract_from_item(it)
            if r:
                results.append(r)

        # fallback ساده در صورتی که Instant Answer خبری برنگرداند:
        if not results:
            # از نسخه HTML جستجو اسکرپینگ ساده انجام می‌دهیم (فقط fallback)
            html_resp = requests.get("https://duckduckgo.com/html", params={"q": query + " news", "ia": "news"}, timeout=REQUEST_TIMEOUT)
            html = html_resp.text
            # پیدا کردن لینک‌هایی که با /l/?kh= ... یا با http شروع می‌کنند
            links = re.findall(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', html, flags=re.IGNORECASE|re.DOTALL)
            seen = set()
            for url, anchor in links:
                if len(results) >= max_results:
                    break
                title = re.sub('<[^>]+>', '', anchor).strip()
                if url in seen or not title:
                    continue
                seen.add(url)
                results.append({"title": title, "url": url, "snippet": title})
        return results[:max_results]
    except Exception as e:
        # در صورت خطا، لیست خالی برمی‌گردانیم تا کد اصلی بتواند پیام مناسب نمایش دهد
        print("ddg_news_search error:", e)
        traceback.print_exc()
        return []

def try_parse_json_from_text(text):
    """
    سعی می‌کند یک شیء JSON داخل یک متن آزاد پیدا کند و پارس کند.
    اگر موفق شد دیکشنری برمی‌گرداند، در غیر این صورت None.
    """
    text = text.strip()
    # پیدا کردن اولین و آخرین براکت های {} که ممکن است JSON را در بر بگیرند
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1 and end > start:
        candidate = text[start:end+1]
        try:
            return json.loads(candidate)
        except Exception:
            # تلاش برای پاکسازی نقل‌قول‌های نامناسب
            pass
    # تلاش مستقیم
    try:
        return json.loads(text)
    except Exception:
        return None

def send_to_local_model(prompt_text, system_instructions=None, prefer_chat=True, max_tokens=800, temperature=0.0):
    """
    تلاش می‌کند تا prompt را به LM Studio ارسال کند. چند اندپوینت سازگار با OpenAI را امتحان می‌کند:
     - /v1/chat/completions   (messages)
     - /v1/completions        (prompt as text)
     - /v1/generate           (فرمت ممکن)
    بازگشتی: دیکشنری با کلیدهای: success(bool), content(str), raw(response_json or text), error(str)
    """
    headers = {"Content-Type": "application/json"}
    if LMSTUDIO_API_KEY:
        headers["Authorization"] = f"Bearer {LMSTUDIO_API_KEY}"

    # آماده‌سازی پیام‌ها برای chat
    messages = []
    if system_instructions:
        messages.append({"role": "system", "content": system_instructions})
    messages.append({"role": "user", "content": prompt_text})

    endpoints = [
        ("/v1/chat/completions", "chat"),
        ("/v1/completions", "completions"),
        ("/v1/generate", "generate"),
    ]

    for ep, etype in endpoints:
        url = LMSTUDIO_BASE.rstrip("/") + ep
        try:
            if etype == "chat":
                body = {
                    "model": LM_MODEL or "local-model",
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                }
                resp = requests.post(url, headers=headers, json=body, timeout=REQUEST_TIMEOUT)
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                jr = resp.json()
                # محتوای پاسخ را استخراج می‌کنیم با چند فرمت ممکن
                content = None
                if "choices" in jr and isinstance(jr["choices"], list) and jr["choices"]:
                    ch = jr["choices"][0]
                    if "message" in ch and isinstance(ch["message"], dict):
                        content = ch["message"].get("content")
                    elif "text" in ch:
                        content = ch.get("text")
                if content is None:
                    # برخی پیاده‌سازی‌ها ممکن است structure متفاوتی داشته باشند:
                    # تلاش می‌کنیم به صورت رشته کل JSON را به متن تبدیل کنیم
                    content = jr.get("output") or jr.get("text") or json.dumps(jr)
                return {"success": True, "content": content, "raw": jr, "error": None}
            elif etype == "completions":
                prompt = "\n".join([m["content"] for m in messages])
                body = {
                    "model": LM_MODEL or "local-model",
                    "prompt": prompt,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                }
                resp = requests.post(url, headers=headers, json=body, timeout=REQUEST_TIMEOUT)
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                jr = resp.json()
                content = None
                if "choices" in jr and jr["choices"]:
                    content = jr["choices"][0].get("text")
                if content is None:
                    content = json.dumps(jr)
                return {"success": True, "content": content, "raw": jr, "error": None}
            elif etype == "generate":
                prompt = "\n".join([m["content"] for m in messages])
                body = {
                    "model": LM_MODEL or "local-model",
                    "prompt": prompt,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                }
                resp = requests.post(url, headers=headers, json=body, timeout=REQUEST_TIMEOUT)
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                jr = resp.json()
                # ممکن است در 'data' یا 'output' محتوا باشد
                content = None
                if "data" in jr and isinstance(jr["data"], list) and jr["data"]:
                    content = jr["data"][0].get("text") or jr["data"][0].get("content")
                if content is None:
                    content = jr.get("output") or json.dumps(jr)
                return {"success": True, "content": content, "raw": jr, "error": None}
        except Exception as e:
            # ادامه می‌دهیم تا اندپوینت بعدی امتحان شود
            print(f"endpoint {url} error:", e)
            continue
    return {"success": False, "content": None, "raw": None, "error": "No working endpoints or all endpoints returned errors."}

def build_prompt_for_model(user_claim, news_items):
    """
    ساخت prompt: درخواست خلاصه‌ی منابع و ارزیابی صحت ادعا.
    از مدل خواسته می‌شود تا خروجی را در قالب JSON با فیلدهای مشخص برگرداند تا بتوانیم پارس کنیم.
    """

    system = (
        "شما یک دستیار هوش مصنوعی هستید که باید بر اساس منابع خبری داده‌شده:"
        " 1) یک خلاصه کوتاه (3-5 جمله) ارائه دهید،"
        " 2) بررسی کنید آیا ادعای کاربر بر اساس این منابع 'صحیح'، 'نادرست' یا 'نامشخص' است،"
        " 3) دلایل و شواهد (شامل اشاره به منابع/آدرس‌ها یا تیترها) بنویسید،"
        " 4) یک مقدار confidence بین 0.0 تا 1.0 بدهید."
        "لطفاً خروجی نهایی را دقیقاً به صورت JSON بدون توضیحات اضافه بازگردانید با فیلدهای: summary, verdict, confidence, evidence(list of strings), explanation."
        "اگر اطلاعات کافی نیست، verdict را 'نامشخص' بگذارید و دلیل آن را توضیح دهید."
    )

    news_texts = []
    for i, n in enumerate(news_items, start=1):
        news_texts.append(f"Source {i} Title: {n.get('title')}\nURL: {n.get('url')}\nSnippet: {n.get('snippet')}\n")

    prompt = (
        f"User claim/question: {user_claim}\n\n"
        f"Collected news items ({len(news_items)}):\n" + "\n---\n".join(news_texts) + "\n\n"
        "Task: Summarize the collected news items and decide whether the user's claim is supported by these sources. "
        "Return result as JSON with keys: summary, verdict, confidence, evidence, explanation. "
        "Do not add any commentary outside the JSON."
    )

    return system, prompt

# ---------- GUI و منطق برنامه ----------
class App:
    def __init__(self, root):
        self.root = root
        root.title("خبر/ادعا — جمع‌آوری و اعتبارسنجی (DuckDuckGo + LM Studio)")
        root.geometry("800x600")

        lbl = tk.Label(root, text="جمله (خبر، ادعا یا سؤال) خود را وارد کنید:")
        lbl.pack(anchor="w", padx=8, pady=(8,0))

        self.entry = tk.Entry(root, font=("TkDefaultFont", 12))
        self.entry.pack(fill="x", padx=8, pady=6)
        self.entry.bind("<Return>", lambda e: self.on_submit())

        btn_frame = tk.Frame(root)
        btn_frame.pack(fill="x", padx=8)
        self.btn = tk.Button(btn_frame, text="جستجو و بررسی", command=self.on_submit)
        self.btn.pack(side="left")
        self.clear_btn = tk.Button(btn_frame, text="پاک کردن", command=self.clear_all)
        self.clear_btn.pack(side="left", padx=6)

        status_lbl = tk.Label(root, text="خروجی:")
        status_lbl.pack(anchor="w", padx=8, pady=(10,0))

        self.output = scrolledtext.ScrolledText(root, wrap="word", state="normal", font=("TkDefaultFont", 11))
        self.output.pack(fill="both", expand=True, padx=8, pady=6)

    def clear_all(self):
        self.entry.delete(0, tk.END)
        self.output.configure(state="normal")
        self.output.delete("1.0", tk.END)
        self.output.configure(state="disabled")

    def on_submit(self):
        claim = self.entry.get().strip()
        if not claim:
            messagebox.showwarning("ورودی خالی", "لطفاً جمله یا ادعای خود را وارد کنید.")
            return
        # اجرای پروسه در یک ترد برای جلوگیری از قفل شدن UI
        t = threading.Thread(target=self.process_claim, args=(claim,), daemon=True)
        t.start()

    def append_output(self, text):
        self.output.configure(state="normal")
        self.output.insert(tk.END, text + "\n")
        self.output.see(tk.END)
        self.output.configure(state="disabled")

    def process_claim(self, claim):
        # غیرفعال کردن دکمه‌ها
        self.btn.configure(state="disabled")
        self.clear_btn.configure(state="disabled")
        self.append_output("=== شروع پردازش ===")
        self.append_output(f"ادعا/سوال کاربر: {claim}\n")
        try:
            self.append_output("در حال جستجوی اخبار مرتبط در DuckDuckGo...")
            news = ddg_news_search(claim, max_results=MAX_NEWS)
            if not news:
                self.append_output("هیچ نتیجه‌ای از DuckDuckGo برگشت داده نشد.")
                # امکان ادامه دادن بدون منابع یا نمایش خطا
                self.append_output("متوقف شد.")
                return

            self.append_output(f"{len(news)} منبع یافت شد:\n")
            for i, n in enumerate(news, start=1):
                self.append_output(f"[{i}] {n.get('title')}\nURL: {n.get('url')}\nSnippet: {n.get('snippet')}\n")

            self.append_output("در حال ارسال اطلاعات به مدل محلی برای خلاصه و ارزیابی...")
            system_inst, prompt = build_prompt_for_model(claim, news)
            resp = send_to_local_model(prompt, system_instructions=system_inst, max_tokens=800, temperature=0.0)
            if not resp["success"]:
                self.append_output("خطا در ارتباط با مدل محلی: " + str(resp.get("error")))
                self.append_output("پاسخ خام: " + str(resp.get("raw")))
                return

            model_text = resp.get("content") or ""
            self.append_output("پاسخ مدل (خام):\n" + model_text + "\n")

            parsed = try_parse_json_from_text(model_text)
            if parsed:
                # نمایش زیبا
                summary = parsed.get("summary", "")
                verdict = parsed.get("verdict", "")
                confidence = parsed.get("confidence", "")
                evidence = parsed.get("evidence", [])
                explanation = parsed.get("explanation", "")

                self.append_output("=== خلاصه (خلاصه‌شده توسط مدل) ===")
                self.append_output(summary + "\n")
                self.append_output(f"=== نتیجه بررسی ادعا ===\nVerdict: {verdict}\nConfidence: {confidence}\n")
                self.append_output("Evidence:")
                for ev in evidence:
                    self.append_output("- " + ev)
                self.append_output("\nExplanation:\n" + explanation)
            else:
                self.append_output("عدم توانایی در پارس کردن JSON خروجی مدل. متن کامل خروجی در بالا نمایش داده شده است.")
        except Exception as e:
            self.append_output("خطا در پردازش: " + str(e))
            traceback.print_exc()
        finally:
            self.append_output("\n=== پایان پردازش ===\n")
            self.btn.configure(state="normal")
            self.clear_btn.configure(state="normal")

def main():
    root = tk.Tk()
    app = App(root)
    root.mainloop()

if __name__ == "__main__":
    main()