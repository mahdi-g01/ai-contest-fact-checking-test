import tkinter as tk
from tkinter import scrolledtext, messagebox
import requests
import json
from duckduckgo_search import DDGS
import threading

class NewsVerificationApp:
    def __init__(self, root):
        self.root = root
        self.root.title("سیستم بررسی صحت اخبار")
        self.root.geometry("800x700")
        self.root.configure(bg='#f0f0f0')
        
        # تنظیمات LM Studio
        self.lm_studio_url = "http://127.0.0.1:1234/v1/chat/completions"
        
        # ایجاد رابط کاربری
        self.create_widgets()
    
    def create_widgets(self):
        # عنوان
        title_label = tk.Label(
            self.root, 
            text="سیستم بررسی صحت اخبار با هوش مصنوعی",
            font=("Arial", 16, "bold"),
            bg='#f0f0f0',
            fg='#333'
        )
        title_label.pack(pady=15)
        
        # فریم ورودی
        input_frame = tk.Frame(self.root, bg='#f0f0f0')
        input_frame.pack(pady=10, padx=20, fill='x')
        
        tk.Label(
            input_frame, 
            text="خبر یا سوال خود را وارد کنید:",
            font=("Arial", 12),
            bg='#f0f0f0'
        ).pack(anchor='w')
        
        self.query_text = tk.Text(
            input_frame, 
            height=4, 
            font=("Arial", 11),
            wrap='word',
            relief='solid',
            borderwidth=1
        )
        self.query_text.pack(pady=5, fill='x')
        
        # دکمه جستجو
        self.search_button = tk.Button(
            self.root,
            text="بررسی و تحلیل",
            font=("Arial", 12, "bold"),
            bg='#4CAF50',
            fg='white',
            command=self.start_verification,
            cursor='hand2',
            relief='raised',
            padx=20,
            pady=10
        )
        self.search_button.pack(pady=10)
        
        # نوار پیشرفت (متن)
        self.status_label = tk.Label(
            self.root,
            text="",
            font=("Arial", 10),
            bg='#f0f0f0',
            fg='#666'
        )
        self.status_label.pack()
        
        # فریم نتایج
        results_frame = tk.Frame(self.root, bg='#f0f0f0')
        results_frame.pack(pady=10, padx=20, fill='both', expand=True)
        
        tk.Label(
            results_frame, 
            text="نتایج تحلیل:",
            font=("Arial", 12, "bold"),
            bg='#f0f0f0'
        ).pack(anchor='w')
        
        self.result_text = scrolledtext.ScrolledText(
            results_frame,
            font=("Arial", 10),
            wrap='word',
            relief='solid',
            borderwidth=1,
            bg='#ffffff'
        )
        self.result_text.pack(pady=5, fill='both', expand=True)
        self.result_text.config(state='disabled')
    
    def start_verification(self):
        """شروع فرآیند بررسی در یک thread جداگانه"""
        query = self.query_text.get("1.0", "end-1c").strip()
        
        if not query:
            messagebox.showwarning("هشدار", "لطفاً یک خبر یا سوال وارد کنید")
            return
        
        # غیرفعال کردن دکمه در حین پردازش
        self.search_button.config(state='disabled')
        self.update_status("در حال جستجو...")
        
        # اجرای بررسی در thread جداگانه
        thread = threading.Thread(target=self.verify_news, args=(query,))
        thread.daemon = True
        thread.start()
    
    def update_status(self, message):
        """به‌روزرسانی وضعیت"""
        self.status_label.config(text=message)
        self.root.update_idletasks()
    
    def search_duckduckgo(self, query, max_results=3):
        """جستجوی اخبار از DuckDuckGo"""
        try:
            self.update_status(f"جستجوی اخبار مرتبط با: {query[:50]}...")
            
            ddgs = DDGS()
            results = ddgs.news(
                keywords=query,
                region="wt-wt",
                safesearch="moderate",
                timelimit="m",  # اخبار ماه گذشته
                max_results=max_results
            )
            
            return list(results)
        
        except Exception as e:
            print(f"خطا در جستجو: {e}")
            return []
    
    def analyze_with_lm_studio(self, query, news_data):
        """تحلیل اخبار با استفاده از LM Studio"""
        try:
            self.update_status("در حال تحلیل با مدل زبانی...")
            
            # آماده‌سازی محتوای اخبار
            news_summary = "\n\n".join([
                f"خبر {i+1}:\nعنوان: {item.get('title', 'بدون عنوان')}\n"
                f"منبع: {item.get('source', 'نامشخص')}\n"
                f"تاریخ: {item.get('date', 'نامشخص')}\n"
                f"خلاصه: {item.get('body', 'بدون توضیح')}\n"
                f"لینک: {item.get('url', 'ندارد')}"
                for i, item in enumerate(news_data)
            ])
            
            # ایجاد پرامپت فارسی
            prompt = f"""تو یک تحلیلگر خبری هستی. بر اساس اخبار زیر که از موتور جستجو دریافت کرده‌ام، به سوال یا ادعای کاربر پاسخ بده:

سوال/ادعای کاربر: {query}

اخبار یافت شده:
{news_summary}

لطفاً موارد زیر را انجام بده:
1. خلاصه‌ای از اخبار یافت شده ارائه کن
2. بررسی کن که آیا سوال یا ادعای کاربر بر اساس این اخبار صحت دارد یا خیر
3. نتیجه‌گیری نهایی خود را به صورت واضح بیان کن (صحیح، نادرست، نیاز به بررسی بیشتر)
4. اگر اطلاعات ناقص است، این موضوع را ذکر کن

پاسخ خود را به فارسی و به صورت ساختاریافته بنویس."""

            # ارسال درخواست به LM Studio
            headers = {"Content-Type": "application/json"}
            data = {
                "model": "local-model",  # نام مدل در LM Studio
                "messages": [
                    {
                        "role": "system",
                        "content": "تو یک تحلیلگر خبری حرفه‌ای و دقیق هستی که اخبار را بررسی و صحت آنها را تایید می‌کنی."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "temperature": 0.7,
                "max_tokens": 2000
            }
            
            response = requests.post(
                self.lm_studio_url,
                headers=headers,
                json=data,
                timeout=120
            )
            
            if response.status_code == 200:
                result = response.json()
                analysis = result['choices'][0]['message']['content']
                return analysis
            else:
                return f"خطا در دریافت پاسخ از مدل: {response.status_code}\n{response.text}"
        
        except requests.exceptions.ConnectionError:
            return "خطا: نمی‌توان به LM Studio متصل شد. لطفاً اطمینان حاصل کنید که LM Studio در حال اجرا است و یک مدل بارگذاری شده است."
        except requests.exceptions.Timeout:
            return "خطا: زمان انتظار برای پاسخ از مدل به پایان رسید."
        except Exception as e:
            return f"خطای غیرمنتظره: {str(e)}"
    
    def verify_news(self, query):
        """فرآیند اصلی بررسی خبر"""
        try:
            # پاک کردن نتایج قبلی
            self.result_text.config(state='normal')
            self.result_text.delete(1.0, tk.END)
            self.result_text.config(state='disabled')
            
            # جستجوی اخبار
            news_results = self.search_duckduckgo(query)
            
            if not news_results:
                self.display_result("متأسفانه هیچ خبر مرتبطی یافت نشد. لطفاً کلمات کلیدی دیگری امتحان کنید.")
                return
            
            # نمایش اخبار یافت شده
            news_display = f"تعداد اخبار یافت شده: {len(news_results)}\n\n"
            news_display += "=" * 80 + "\n\n"
            
            for i, news in enumerate(news_results, 1):
                news_display += f"خبر {i}:\n"
                news_display += f"عنوان: {news.get('title', 'بدون عنوان')}\n"
                news_display += f"منبع: {news.get('source', 'نامشخص')}\n"
                news_display += f"تاریخ: {news.get('date', 'نامشخص')}\n"
                news_display += f"خلاصه: {news.get('body', 'بدون توضیح')}\n"
                news_display += f"لینک: {news.get('url', 'ندارد')}\n"
                news_display += "-" * 80 + "\n\n"
            
            self.display_result(news_display)
            
            # تحلیل با LM Studio
            analysis = self.analyze_with_lm_studio(query, news_results)
            
            # نمایش تحلیل
            analysis_display = "\n" + "=" * 80 + "\n"
            analysis_display += "تحلیل هوش مصنوعی:\n"
            analysis_display += "=" * 80 + "\n\n"
            analysis_display += analysis
            
            self.display_result(analysis_display)
            
            self.update_status("تحلیل با موفقیت انجام شد")
        
        except Exception as e:
            error_msg = f"خطای غیرمنتظره: {str(e)}"
            self.display_result(error_msg)
            self.update_status("خطا در انجام تحلیل")
        
        finally:
            # فعال کردن دوباره دکمه
            self.search_button.config(state='normal')
    
    def display_result(self, text):
        """نمایش نتیجه در text widget"""
        self.result_text.config(state='normal')
        self.result_text.insert(tk.END, text)
        self.result_text.see(tk.END)
        self.result_text.config(state='disabled')


def main():
    root = tk.Tk()
    app = NewsVerificationApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()