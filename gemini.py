import tkinter as tk
from tkinter import scrolledtext, messagebox
import requests
import json
import threading
from duckduckgo_search import DDGS

class NewsFactCheckerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("دستیار هوشمند بررسی اخبار")
        self.root.geometry("700x600")
        
        # تنظیمات فونت
        self.font_style = ("Tahoma", 10)
        
        # 1. بخش ورودی کاربر
        self.label = tk.Label(root, text=":لطفا جمله، خبر یا سوال خود را وارد کنید", font=("Tahoma", 11, "bold"))
        self.label.pack(pady=10)
        
        self.user_input = tk.Entry(root, width=80, font=self.font_style)
        self.user_input.pack(pady=5)
        
        # دکمه بررسی
        self.btn_check = tk.Button(root, text="بررسی صحت خبر", command=self.start_process, 
                                   bg="#4CAF50", fg="white", font=("Tahoma", 11, "bold"))
        self.btn_check.pack(pady=15)
        
        # بخش نمایش وضعیت
        self.status_label = tk.Label(root, text="آماده", fg="gray", font=("Tahoma", 9))
        self.status_label.pack()

        # بخش نمایش نتیجه
        self.result_area = scrolledtext.ScrolledText(root, width=80, height=25, font=self.font_style)
        self.result_area.pack(pady=10)

    def start_process(self):
        """شروع پروسه در یک ترد جداگانه برای جلوگیری از فریز شدن برنامه"""
        query = self.user_input.get()
        if not query:
            messagebox.showwarning("خطا", "لطفا متنی را وارد کنید.")
            return
        
        self.result_area.delete(1.0, tk.END)
        self.btn_check.config(state=tk.DISABLED)
        self.status_label.config(text="در حال جستجو در DuckDuckGo...", fg="blue")
        
        # اجرای عملیات سنگین در ترد جداگانه
        threading.Thread(target=self.process_logic, args=(query,), daemon=True).start()

    def process_logic(self, query):
        try:
            # 2. دریافت اخبار از DuckDuckGo
            news_results = self.get_duckduckgo_news(query)
            
            if not news_results:
                self.update_ui("خبری مرتبط با این موضوع یافت نشد.", "پایان یافته")
                return

            self.update_status("در حال پردازش با مدل زبانی (LM Studio)...")
            
            # آماده‌سازی متن برای ارسال به مدل
            context_text = ""
            for i, news in enumerate(news_results, 1):
                context_text += f"News {i}:\nTitle: {news.get('title')}\nSnippet: {news.get('body')}\nSource: {news.get('source')}\n\n"

            # 3. ارسال به LM Studio
            llm_response = self.query_lm_studio(user_claim=query, context=context_text)
            
            # نمایش نهایی
            final_output = f"--- نتایج جستجو ---\n{context_text}\n" \
                           f"---------------------------------\n" \
                           f"--- تحلیل هوش مصنوعی ---\n{llm_response}"
            
            self.update_ui(final_output, "پایان یافت")

        except Exception as e:
            self.update_ui(f"خطایی رخ داد: {str(e)}", "خطا")

    def get_duckduckgo_news(self, query):
        """جستجوی 3 خبر آخر با استفاده از کتابخانه DDGS"""
        results = []
        try:
            with DDGS() as ddgs:
                # جستجوی اخبار، محدود به 3 نتیجه
                ddg_gen = ddgs.news(query, max_results=3)
                for r in ddg_gen:
                    results.append(r)
        except Exception as e:
            print(f"DDG Error: {e}")
        return results

    def query_lm_studio(self, user_claim, context):
        """ارسال درخواست به LM Studio لوکال"""
        url = "http://127.0.0.1:1234/v1/chat/completions"
        
        headers = {
            "Content-Type": "application/json"
        }
        
        # ساختن پرامپت سیستم و کاربر
        system_prompt = (
            "You are a helpful fact-checking assistant. "
            "You will receive a user claim and a list of recent news articles. "
            "Your task is to: 1. Summarize the news found. 2. Verify if the user's claim is true based on the news."
            "Answer in Persian (Farsi)."
        )
        
        user_prompt = f"User Claim/Question: {user_claim}\n\nRecent News Found:\n{context}"
        
        data = {
            "model": "local-model",  # نام مدل در LM Studio معمولا مهم نیست اما باید باشد
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.7
        }

        try:
            response = requests.post(url, headers=headers, data=json.dumps(data))
            
            if response.status_code == 200:
                result_json = response.json()
                return result_json['choices'][0]['message']['content']
            else:
                return f"Error from LM Studio: {response.status_code} - {response.text}"
                
        except requests.exceptions.ConnectionError:
            return "خطا: ارتباط با LM Studio برقرار نشد. لطفا مطمئن شوید سرور روی پورت 1234 فعال است."

    def update_status(self, text):
        self.status_label.config(text=text)

    def update_ui(self, text, status):
        """بروزرسانی رابط کاربری از ترد اصلی"""
        self.result_area.delete(1.0, tk.END)
        self.result_area.insert(tk.END, text)
        self.status_label.config(text=status)
        self.btn_check.config(state=tk.NORMAL)

if __name__ == "__main__":
    root = tk.Tk()
    app = NewsFactCheckerApp(root)
    root.mainloop()