import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import requests
from bs4 import BeautifulSoup
import re
import time
import threading
import os
import sys
import zipfile
import shutil
import random
import urllib.parse
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import WebDriverException, TimeoutException, NoSuchElementException

class EmailScraperGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Google Maps → Contacts Scraper v3.5 - Emails + Phones + Social 2026")
        self.root.geometry("1200x900")
        
        self.driver = None
        self.business_data = []  # list of dicts: {'name':, 'website':, 'phone':, 'social':[], 'emails':[]}
        self.driver_path = None
        self.debug_mode = False
        
        self.setup_gui()
        self.auto_setup_driver()
    
    def auto_setup_driver(self):
        def setup():
            self.log("🔍 Checking ChromeDriver...")
            driver_paths = ["./chromedriver.exe", "./chromedriver", "chromedriver.exe"]
            for path in driver_paths:
                if os.path.exists(path):
                    self.driver_path = path
                    self.root.after(0, lambda: self.status_var.set("✅ ChromeDriver Ready!"))
                    self.log("✅ Found ChromeDriver")
                    return
            
            self.log("📥 Downloading ChromeDriver...")
            self.download_chromedriver()
        
        threading.Thread(target=setup, daemon=True).start()
    
    def download_chromedriver(self):
        try:
            url = "https://storage.googleapis.com/chrome-for-testing-public/131.0.6778.72/win64/chromedriver-win64.zip"
            response = requests.get(url, stream=True)
            with open("temp_driver.zip", "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            with zipfile.ZipFile("temp_driver.zip", 'r') as zip_ref:
                zip_ref.extractall("./")
            
            if os.path.exists("./chromedriver-win64/chromedriver.exe"):
                shutil.move("./chromedriver-win64/chromedriver.exe", "./chromedriver.exe")
                self.driver_path = "./chromedriver.exe"
            
            os.remove("temp_driver.zip")
            shutil.rmtree("./chromedriver-win64", ignore_errors=True)
            
            self.root.after(0, lambda: self.status_var.set("✅ ChromeDriver Installed!"))
            self.log("🎉 ChromeDriver ready!")
            
        except Exception as e:
            self.log(f"❌ Download failed: {str(e)}")
    
    def setup_gui(self):
        main_frame = ttk.Frame(self.root, padding="15")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        ttk.Label(main_frame, text="Keyword (e.g. dentist Gujranwala):", font=('Arial', 11, 'bold')).grid(row=0, column=0, sticky=tk.W, pady=5)
        self.keyword_var = tk.StringVar(value="dentist Gujranwala")
        ttk.Entry(main_frame, textvariable=self.keyword_var, width=60).grid(row=0, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=5, padx=10)
        
        ttk.Label(main_frame, text="Max Businesses:", font=('Arial', 11, 'bold')).grid(row=1, column=0, sticky=tk.W, pady=15)
        self.max_results_var = tk.StringVar(value="30")
        ttk.Entry(main_frame, textvariable=self.max_results_var, width=10).grid(row=1, column=1, sticky=tk.W, pady=15)
        
        self.debug_var = tk.BooleanVar()
        ttk.Checkbutton(main_frame, text="🐛 Debug Mode", variable=self.debug_var).grid(row=2, column=1, sticky=tk.W, pady=5)
        
        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=3, column=0, columnspan=3, pady=20)
        self.start_btn = ttk.Button(btn_frame, text="🚀 START", command=self.start_scraping)
        self.start_btn.pack(side=tk.LEFT, padx=15)
        ttk.Button(btn_frame, text="🗑️ Clear", command=self.clear_results).pack(side=tk.LEFT)
        
        self.progress = ttk.Progressbar(main_frame, mode='indeterminate', length=600)
        self.progress.grid(row=4, column=0, columnspan=3, sticky=tk.EW, pady=10)
        
        self.status_var = tk.StringVar(value="Ready...")
        ttk.Label(main_frame, textvariable=self.status_var, foreground="blue").grid(row=5, column=0, columnspan=3, pady=10)
        
        ttk.Label(main_frame, text="Live Logs & Results:", font=('Arial', 12, 'bold')).grid(row=6, column=0, sticky=tk.W, pady=10)
        self.results_text = scrolledtext.ScrolledText(main_frame, height=32, width=140, font=('Consolas', 9))
        self.results_text.grid(row=7, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        
        stats_frame = ttk.Frame(main_frame)
        stats_frame.grid(row=8, column=0, columnspan=3, pady=10, sticky=tk.EW)
        self.stats_var = tk.StringVar(value="Businesses: 0 | Phones: 0 | Emails: 0 | Social: 0")
        ttk.Label(stats_frame, textvariable=self.stats_var, font=('Arial', 12, 'bold'), foreground="green").pack(side=tk.LEFT)
        ttk.Button(stats_frame, text="💾 EXPORT ALL", command=self.export_results).pack(side=tk.RIGHT, padx=20)
        
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(7, weight=1)
    
    def log(self, message):
        def update():
            ts = time.strftime("%H:%M:%S")
            self.results_text.insert(tk.END, f"[{ts}] {message}\n")
            self.results_text.see(tk.END)
            self.root.update()
        self.root.after(0, update)
    
    def update_status(self, status):
        self.root.after(0, lambda: self.status_var.set(status))
    
    def update_stats(self):
        phones = sum(1 for b in self.business_data if b.get('phone'))
        emails = sum(len(b.get('emails', [])) for b in self.business_data)
        socials = sum(len(b.get('social', [])) for b in self.business_data)
        self.stats_var.set(f"Businesses: {len(self.business_data)} | Phones: {phones} | Emails: {emails} | Social: {socials}")
    
    def stealth_driver(self):
        options = Options()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
        options.add_experimental_option('useAutomationExtension', False)
        
        uas = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
        ]
        options.add_argument(f"--user-agent={random.choice(uas)}")
        options.add_argument("--window-size=1366,768")
        
        service = Service(self.driver_path)
        driver = webdriver.Chrome(service=service, options=options)
        
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        return driver
    
    def extract_emails_advanced(self, text):
        patterns = [
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
            r'[\w\.-]+@[\w\.-]+\.\w{2,}',
        ]
        emails = set(re.findall('|'.join(patterns), text, re.IGNORECASE))
        valid = [e.lower().strip('" ') for e in emails if re.match(r'^[\w\.-]+@[\w\.-]+\.\w{2,}$', e.lower())]
        return list(set(valid))
    
    def scrape_maps_business_data(self, keyword, max_results):
        encoded = urllib.parse.quote_plus(keyword)
        self.driver.get(f"https://www.google.com/maps/search/{encoded}")
        self.log(f"Opened Maps search: {keyword}")
        
        try:
            WebDriverWait(self.driver, 20).until(EC.presence_of_element_located((By.CSS_SELECTOR, '[role="feed"], .Nv2PK, .hfpxzc')))
        except:
            self.log("⚠️ Listings not loading - CAPTCHA / block?")
            return []
        
        collected = 0
        last_height = self.driver.execute_script("return document.body.scrollHeight")
        businesses = []
        
        while collected < max_results:
            self.driver.execute_script("window.scrollBy(0, 1800);")
            time.sleep(random.uniform(2.8, 5.5))
            
            listing_selectors = ['.Nv2PK', '[role="article"]', '.hfpxzc', '.THOPZb']
            listings = []
            for sel in listing_selectors:
                listings.extend(self.driver.find_elements(By.CSS_SELECTOR, sel))
            
            for listing in listings:
                if collected >= max_results:
                    break
                try:
                    listing.click()
                    time.sleep(random.uniform(2.2, 4.5))
                    
                    data = {'name': '', 'website': '', 'phone': '', 'social': [], 'emails': []}
                    
                    # Business name (fallback)
                    try:
                        name_elem = self.driver.find_element(By.CSS_SELECTOR, 'h1.DUWcbe, .tAiQdd h1, .fontHeadlineLarge')
                        data['name'] = name_elem.text.strip()
                    except:
                        pass
                    
                    # Website
                    for sel in [
                        'a[data-item-id="authority"]',
                        'a[href^="http"][aria-label*="Website"]',
                        'a[aria-label*="Website"]'
                    ]:
                        try:
                            elem = self.driver.find_element(By.CSS_SELECTOR, sel)
                            url = elem.get_attribute('href')
                            if url and 'google' not in url.lower():
                                data['website'] = url
                                break
                        except:
                            pass
                    
                    # Phone number (most reliable selectors)
                    phone_selectors = [
                        'button[data-item-id*="phone:tel:"] div.fontBodyMedium',
                        'button[aria-label*="Call"] div.fontBodyMedium',
                        'button[data-tooltip*="Copy phone number"] + div',
                        '//button[contains(@data-item-id, "phone:tel:")]//div[contains(@class, "fontBodyMedium")]'
                    ]
                    for sel in phone_selectors:
                        try:
                            if sel.startswith('//'):
                                elem = self.driver.find_element(By.XPATH, sel)
                            else:
                                elem = self.driver.find_element(By.CSS_SELECTOR, sel)
                            phone = re.sub(r'\D', '', elem.text.strip())  # clean to digits
                            if len(phone) > 8:
                                data['phone'] = f"+{phone}" if not phone.startswith('+') else phone
                                break
                        except:
                            pass
                    
                    # Social media links (if present)
                    social_domains = ['facebook.com', 'instagram.com', 'linkedin.com', 'youtube.com', 'tiktok.com']
                    links = self.driver.find_elements(By.CSS_SELECTOR, 'a[href*="http"]')
                    for link in links:
                        href = link.get_attribute('href') or ''
                        if any(domain in href.lower() for domain in social_domains):
                            data['social'].append(href)
                    
                    if data['website'] or data['phone']:
                        businesses.append(data)
                        collected += 1
                        self.log(f"[{collected}/{max_results}] {data['name'] or 'Unnamed'} | Phone: {data['phone'] or '-'} | Website: {data['website'] or '-'} | Social: {len(data['social'])}")
                        self.business_data = businesses
                        self.update_stats()
                    
                except Exception as e:
                    if self.debug_mode:
                        self.log(f"Listing skip: {str(e)[:70]}")
            
            new_height = self.driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height and collected < max_results:
                break
            last_height = new_height
        
        return businesses
    
    def extract_from_website(self, website):
        if not website:
            return []
        try:
            self.driver.get(website)
            WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2.2)
            
            html = self.driver.page_source
            soup = BeautifulSoup(html, 'html.parser')
            text = ' '.join(soup.stripped_strings)
            
            emails = self.extract_emails_advanced(text)
            
            # mailto:
            for a in soup.find_all('a', href=re.compile(r'^mailto:', re.I)):
                mail = a['href'].replace('mailto:', '').split('?')[0].strip().lower()
                if '@' in mail:
                    emails.append(mail)
            
            # Cloudflare simple decode
            for cf in re.findall(r'data-cfemail="([a-f0-9]{30,})"', html):
                try:
                    first = int(cf[:2], 16)
                    decoded = ''.join(chr(c ^ first) for c in bytes.fromhex(cf[2:]))
                    if '@' in decoded:
                        emails.append(decoded.lower())
                except:
                    pass
            
            return list(set([e for e in emails if '@' in e and '.' in e.split('@')[-1]]))
        
        except Exception as e:
            self.log(f"Website fail {website[:50]}...: {str(e)[:60]}")
            return []
    
    def start_scraping(self):
        keyword = self.keyword_var.get().strip()
        if not keyword:
            messagebox.showerror("Error", "Keyword required!")
            return
        
        if not self.driver_path or not os.path.exists(self.driver_path):
            messagebox.showerror("Error", "ChromeDriver not found!")
            return
        
        try:
            max_r = int(self.max_results_var.get())
        except:
            max_r = 30
        
        self.start_btn.config(state="disabled")
        self.progress.start()
        self.clear_results()
        self.business_data = []
        self.debug_mode = self.debug_var.get()
        
        threading.Thread(target=self.run_scraping, args=(keyword, max_r), daemon=True).start()
    
    def run_scraping(self, keyword, max_results):
        try:
            self.log(f"Starting: '{keyword}' — max {max_results}")
            self.update_status("Launching stealth browser...")
            self.driver = self.stealth_driver()
            self.log("Browser ready!")
            
            self.update_status("Scraping Maps (phones + social + websites)...")
            businesses = self.scrape_maps_business_data(keyword, max_results)
            
            if not businesses:
                self.log("No data collected — possible block. Try VPN/proxies.")
            else:
                self.update_status("Extracting emails from websites...")
                for i, biz in enumerate(businesses, 1):
                    if biz.get('website'):
                        self.log(f"[{i}/{len(businesses)}] Emails from {biz['website'][:60]}...")
                        biz['emails'] = self.extract_from_website(biz['website'])
                        time.sleep(random.uniform(3.5, 9))
                    self.update_stats()
            
            self.root.after(0, self.scraping_complete)
        
        except Exception as e:
            self.log(f"Critical error: {str(e)}")
            self.root.after(0, lambda: self.scraping_complete(error=str(e)))
        finally:
            if self.driver:
                try:
                    self.driver.quit()
                except:
                    pass
    
    def scraping_complete(self, error=None):
        self.progress.stop()
        self.start_btn.config(state="normal")
        self.update_status("Finished!")
        
        if error:
            messagebox.showerror("Error", error)
            return
        
        total_phones = sum(1 for b in self.business_data if b.get('phone'))
        total_emails = sum(len(b.get('emails', [])) for b in self.business_data)
        total_social = sum(len(b.get('social', [])) for b in self.business_data)
        
        self.log("="*80)
        self.log(f"COMPLETE: {len(self.business_data)} businesses | {total_phones} phones | {total_emails} emails | {total_social} social links")
        for biz in self.business_data:
            line = f"{biz.get('name', 'No name')} | Phone: {biz.get('phone', '-')}"
            if biz.get('emails'):
                line += f" | Emails: {', '.join(biz['emails'])}"
            if biz.get('social'):
                line += f" | Social: {', '.join(biz['social'][:2])} ..."
            self.log(line)
        self.log("="*80)
        
        self.update_stats()
        messagebox.showinfo("Done", f"Scraped {len(self.business_data)} businesses!\nPhones: {total_phones} | Emails: {total_emails} | Social: {total_social}")
    
    def clear_results(self):
        self.results_text.delete(1.0, tk.END)
        self.update_stats()
    
    def export_results(self):
        if not self.business_data:
            messagebox.showwarning("No Data", "Nothing to export!")
            return
        
        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text", "*.txt")],
            initialfile=f"contacts_{self.keyword_var.get().replace(' ', '_')}.txt"
        )
        if filename:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"Keyword: {self.keyword_var.get()}\nTotal businesses: {len(self.business_data)}\n\n")
                f.write("Name\tPhone\tWebsite\tEmails\tSocial Links\n")
                for biz in self.business_data:
                    name = biz.get('name', '')
                    phone = biz.get('phone', '')
                    website = biz.get('website', '')
                    emails = ', '.join(biz.get('emails', []))
                    social = ', '.join(biz.get('social', []))
                    f.write(f"{name}\t{phone}\t{website}\t{emails}\t{social}\n")
            messagebox.showinfo("Exported", f"Saved to {filename}")

if __name__ == "__main__":
    root = tk.Tk()
    app = EmailScraperGUI(root)
    root.mainloop()