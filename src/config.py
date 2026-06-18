"""Configuration settings for the Google Maps scraper."""

# Search queries to use
SEARCH_QUERIES = [
    'construction companies Riyadh Saudi Arabia',
    'شركات المقاولات الرياض',
    'building contractors Riyadh',
    'civil engineering Riyadh'
]

# Scraper settings
HEADLESS_MODE = True  # Set to True to run browser in background
TARGET_RESULTS_PER_QUERY = 100  # Minimum number of results to load per search
MAX_SCROLL_ATTEMPTS = 50  # Maximum number of scroll attempts
SCROLL_DELAY = 2  # Seconds to wait between scrolls
CLICK_DELAY = 2  # Seconds to wait after clicking a business

# Delays between actions (in seconds)
QUERY_DELAY = 5  # Delay between processing different queries
PAGE_LOAD_TIMEOUT = 15  # Timeout for page loads

# Output settings
OUTPUT_FILE = "data/riyadh_construction_companies.csv"
STATE_FILE = "data/scraper_state.json"
LOG_FILE = "logs/scraper.log"
LOG_LEVEL = "INFO"  # Options: DEBUG, INFO, WARNING, ERROR

# CSV column order
CSV_COLUMNS = [
    'company_name',
    'phone',
    'website',
    'address',
    'rating',
    'reviews',
    'latitude',
    'longitude',
    'business_status',
    'opening_hours',
    'types',
    'url',
    'place_id',
    'extracted_at'
]

# Phone number normalization
SAUDI_COUNTRY_CODE = '+966'

# Chrome driver options
CHROME_OPTIONS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-blink-features=AutomationControlled",
    "--lang=en,ar"
]
