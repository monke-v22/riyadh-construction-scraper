import time
import re
import json
import logging
from pathlib import Path
from typing import List, Dict, Optional, Set
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
import pandas as pd
import config


class GoogleMapsScraper:

    def __init__(self, headless: bool = False, log_level: str = "INFO"):
        self.setup_logging(log_level)
        self.driver = self._setup_driver(headless)
        self.results: List[Dict] = []
        self.seen_phones: Set[str] = set()
        self.state_file = Path(config.STATE_FILE)
        self.output_file = Path(config.OUTPUT_FILE)

    def setup_logging(self, log_level: str):
        logging.basicConfig(
            level=getattr(logging, log_level),
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(config.LOG_FILE, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)

    def _setup_driver(self, headless: bool) -> webdriver.Chrome:
        chrome_options = Options()
        chrome_options.binary_location = "/usr/bin/chromium-browser"

        if headless:
            chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--lang=en,ar")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)

        try:
            service = Service("/usr/bin/chromedriver")
            driver = webdriver.Chrome(service=service, options=chrome_options)
        except Exception as e:
            self.logger.warning(f"System chromedriver failed: {e}. Trying ChromeDriverManager...")
            try:
                service = Service(ChromeDriverManager().install())
                driver = webdriver.Chrome(service=service, options=chrome_options)
            except Exception as e2:
                self.logger.error(f"ChromeDriverManager also failed: {e2}")
                raise

        driver.maximize_window()
        self.logger.info("Chrome driver initialized successfully")
        return driver

    def normalize_phone(self, phone: str) -> Optional[str]:
        if not phone:
            return None
        digits = re.sub(r'\D', '', phone)

        if digits.startswith('966'):
            normalized = '+' + digits
        elif digits.startswith('00966'):
            normalized = '+' + digits[2:]
        elif digits.startswith('0') and len(digits) == 10:
            normalized = '+966' + digits[1:]
        elif len(digits) == 9:
            normalized = '+966' + digits
        else:
            self.logger.warning(f"Unclear phone format: {phone}")
            return phone

        return normalized

    def _dismiss_popups(self):
        try:
            consent_selectors = [
                'button[aria-label*="Accept"]',
                'button[aria-label*="Reject"]',
                'button[aria-label*="consent"]',
                'button.VfPpkd-LgbsSe',
                'form[action*="consent"] button',
            ]

            for selector in consent_selectors:
                try:
                    buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for button in buttons:
                        if button.is_displayed():
                            button.click()
                            self.logger.info(f"Dismissed popup with selector: {selector}")
                            time.sleep(1)
                            return
                except Exception:
                    continue

        except Exception as e:
            self.logger.debug(f"No popups found or unable to dismiss: {e}")

    def search_google_maps(self, query: str):
        self.logger.info(f"Searching for: {query}")

        url = f"https://www.google.com/maps/search/{query}"
        self.driver.get(url)

        try:
            WebDriverWait(self.driver, config.PAGE_LOAD_TIMEOUT).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'div[role="feed"]'))
            )
            time.sleep(3)
            self._dismiss_popups()
            self.logger.info("Search results loaded")
        except TimeoutException:
            self.logger.error("Timeout waiting for search results")
            raise

    def scroll_results(self, target_count: int = 100) -> int:
        self.logger.info(f"Starting to scroll for at least {target_count} results")

        try:
            results_panel = self.driver.find_element(By.CSS_SELECTOR, 'div[role="feed"]')

            last_height = 0
            scroll_attempts = 0
            max_scroll_attempts = config.MAX_SCROLL_ATTEMPTS
            no_change_count = 0

            while scroll_attempts < max_scroll_attempts:
                current_results = len(self.driver.find_elements(
                    By.CSS_SELECTOR,
                    'div.Nv2PK'
                ))

                self.logger.info(f"Scroll attempt {scroll_attempts + 1}: {current_results} results loaded")

                if current_results >= target_count:
                    self.logger.info(f"Reached target of {target_count} results")
                    break

                self.driver.execute_script(
                    'arguments[0].scrollTop = arguments[0].scrollHeight',
                    results_panel
                )

                time.sleep(config.SCROLL_DELAY)

                new_height = self.driver.execute_script(
                    'return arguments[0].scrollHeight',
                    results_panel
                )

                if new_height == last_height:
                    no_change_count += 1
                    if no_change_count >= 3:
                        self.logger.info("Reached end of results (no more content loading)")
                        break
                else:
                    no_change_count = 0

                last_height = new_height
                scroll_attempts += 1

            final_count = len(self.driver.find_elements(By.CSS_SELECTOR, 'div.Nv2PK'))
            self.logger.info(f"Scrolling complete: {final_count} results available")
            return final_count

        except Exception as e:
            self.logger.error(f"Error during scrolling: {e}")
            return 0

    def extract_business_data(self, place_url: str, fallback_name: str = None) -> Optional[Dict]:
        try:
            self.driver.get(place_url)
            time.sleep(2)

            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, 'div[role="main"]'))
                )
                time.sleep(1)
            except TimeoutException:
                self.logger.warning("Details panel did not load in time")

            data = {
                'company_name': None,
                'phone': None,
                'website': None,
                'address': None,
                'rating': None,
                'reviews': None,
                'latitude': None,
                'longitude': None,
                'business_status': None,
                'opening_hours': None,
                'types': None,
                'url': None,
                'place_id': None,
                'extracted_at': datetime.now().isoformat()
            }

            try:
                name_elem = self.driver.find_element(By.CSS_SELECTOR, 'div[role="main"] h1')
                if name_elem and name_elem.text.strip():
                    data['company_name'] = name_elem.text.strip()
            except NoSuchElementException:
                self.logger.debug("Company name not found")

            if not data['company_name']:
                data['company_name'] = fallback_name

            try:
                rating_elem = self.driver.find_element(By.CSS_SELECTOR, 'div.F7nice span[aria-hidden]')
                rating_text = rating_elem.text.strip()
                if rating_text:
                    data['rating'] = float(rating_text)
            except (NoSuchElementException, ValueError) as e:
                self.logger.debug(f"Rating not found: {e}")

            try:
                phone_button = self.driver.find_element(
                    By.CSS_SELECTOR,
                    'button[data-item-id*="phone"]'
                )
                phone_text = phone_button.get_attribute('data-item-id')
                phone_match = re.search(r'phone:tel:([\d+\s\-()]+)', phone_text)
                if phone_match:
                    data['phone'] = self.normalize_phone(phone_match.group(1))
            except NoSuchElementException:
                self.logger.debug("Phone number not found")

            try:
                website_link = self.driver.find_element(
                    By.CSS_SELECTOR,
                    'a[data-item-id*="authority"]'
                )
                data['website'] = website_link.get_attribute('href')
            except NoSuchElementException:
                self.logger.debug("Website not found")

            try:
                address_button = self.driver.find_element(
                    By.CSS_SELECTOR,
                    'button[data-item-id*="address"]'
                )
                data['address'] = address_button.get_attribute('aria-label')
            except NoSuchElementException:
                self.logger.debug("Address not found")

            return data

        except Exception as e:
            self.logger.error(f"Error extracting business data: {e}")
            return None

    def scrape_search_results(self):
        try:
            business_elements = self.driver.find_elements(
                By.CSS_SELECTOR,
                'div.Nv2PK'
            )

            urls = []
            names = []
            for el in business_elements:
                try:
                    link = el.find_element(By.CSS_SELECTOR, 'a.hfpxzc')
                    urls.append(link.get_attribute('href'))
                    names.append(el.get_attribute('aria-label'))
                except Exception:
                    continue

            self.logger.info(f"Found {len(urls)} businesses to scrape")

            for idx, (place_url, name) in enumerate(zip(urls, names), 1):
                try:
                    self.logger.info(f"Scraping business {idx}/{len(urls)}: {name}")

                    data = self.extract_business_data(place_url, fallback_name=name)

                    if data and data.get('company_name'):
                        phone = data.get('phone')
                        if phone and phone in self.seen_phones:
                            self.logger.info(f"Duplicate found (phone: {phone}), skipping")
                            continue

                        if phone:
                            self.seen_phones.add(phone)

                        self.results.append(data)
                        self.logger.info(f"Added: {data['company_name']}")
                    else:
                        self.logger.warning(f"Incomplete data for business {idx}")

                except Exception as e:
                    self.logger.error(f"Error processing business {idx}: {e}")
                    continue

        except Exception as e:
            self.logger.error(f"Error scraping search results: {e}")

    def save_state(self, query: str, query_index: int):
        state = {
            'last_query': query,
            'query_index': query_index,
            'results_count': len(self.results),
            'seen_phones': list(self.seen_phones),
            'timestamp': datetime.now().isoformat()
        }

        with open(self.state_file, 'w', encoding='utf-8') as f:
            json.dump(state, f, ensure_ascii=False, indent=2)

        self.logger.info(f"State saved: {query_index} queries completed, {len(self.results)} results")

    def load_state(self) -> Optional[Dict]:
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                    self.logger.info(f"Loaded previous state: {state['results_count']} results")
                    return state
            except Exception as e:
                self.logger.error(f"Error loading state: {e}")
                return None
        return None

    def save_to_csv(self):
        if not self.results:
            self.logger.warning("No results to save")
            return

        df = pd.DataFrame(self.results)

        columns = [c for c in config.CSV_COLUMNS if c in df.columns]
        df = df[columns]

        sort_cols = [c for c in ['rating', 'reviews'] if c in df.columns]
        if sort_cols:
            df = df.sort_values(by=sort_cols, ascending=[False] * len(sort_cols), na_position='last')

        df.to_csv(self.output_file, index=False, encoding='utf-8-sig')

        self.logger.info(f"Saved {len(df)} results to {self.output_file}")
        self.logger.info(f"Summary:")
        self.logger.info(f"  - Total companies: {len(df)}")
        self.logger.info(f"  - With phone: {df['phone'].notna().sum()}")
        self.logger.info(f"  - With website: {df['website'].notna().sum()}")
        self.logger.info(f"  - With rating: {df['rating'].notna().sum()}")
        if df['rating'].notna().any():
            self.logger.info(f"  - Average rating: {df['rating'].mean():.2f}")

    def run(self, queries: List[str], resume: bool = True):
        try:
            start_index = 0

            if resume:
                state = self.load_state()
                if state:
                    response = input("Previous scraping session found. Resume? (y/n): ")
                    if response.lower() == 'y':
                        start_index = state['query_index'] + 1
                        self.seen_phones = set(state['seen_phones'])
                        self.logger.info(f"Resuming from query index {start_index}")

                        if self.output_file.exists():
                            prev_df = pd.read_csv(self.output_file, encoding='utf-8-sig')
                            self.results = prev_df.to_dict('records')
                            self.logger.info(f"Loaded {len(self.results)} previous results")

            for idx, query in enumerate(queries[start_index:], start=start_index):
                self.logger.info(f"\n{'='*60}")
                self.logger.info(f"Processing query {idx + 1}/{len(queries)}: {query}")
                self.logger.info(f"{'='*60}\n")

                try:
                    self.search_google_maps(query)
                    self.scroll_results(target_count=config.TARGET_RESULTS_PER_QUERY)
                    self.scrape_search_results()

                    self.save_state(query, idx)
                    self.save_to_csv()

                    self.logger.info(f"Completed query {idx + 1}/{len(queries)}")

                    if idx < len(queries) - 1:
                        self.logger.info(f"Waiting {config.QUERY_DELAY} seconds before next query...")
                        time.sleep(config.QUERY_DELAY)

                except Exception as e:
                    self.logger.error(f"Error processing query '{query}': {e}")
                    self.save_state(query, idx)
                    continue

            self.save_to_csv()

            self.logger.info("\n" + "="*60)
            self.logger.info("SCRAPING COMPLETED!")
            self.logger.info("="*60)

        except KeyboardInterrupt:
            self.logger.warning("\nScraping interrupted by user")
            self.save_to_csv()
            self.logger.info("Progress saved. Run again with resume=True to continue")

        except Exception as e:
            self.logger.error(f"Fatal error: {e}")
            self.save_to_csv()

        finally:
            self.cleanup()

    def cleanup(self):
        if self.driver:
            self.driver.quit()
            self.logger.info("Browser closed")


def main():
    queries = config.SEARCH_QUERIES

    print("="*60)
    print("Google Maps Scraper - Riyadh Construction Companies")
    print("="*60)
    print(f"Queries to process: {len(queries)}")
    for i, q in enumerate(queries, 1):
        print(f"  {i}. {q}")
    print("="*60)

    scraper = GoogleMapsScraper(headless=config.HEADLESS_MODE, log_level=config.LOG_LEVEL)
    scraper.run(queries, resume=True)


if __name__ == "__main__":
    main()
