"""Google Places API scraper for Riyadh construction companies."""
import os
import time
import json
import logging
from pathlib import Path
from typing import List, Dict, Optional, Set
from datetime import datetime
import requests
import pandas as pd
import re
import config
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class GooglePlacesAPIScraper:
    """Scraper using Google Places API for construction company data."""

    def __init__(self, api_key: str, log_level: str = "INFO"):
        """
        Initialize the Google Places API scraper.

        Args:
            api_key: Google Places API key
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        """
        self.api_key = api_key
        self.base_url = "https://maps.googleapis.com/maps/api/place"
        self.results = []
        self.seen_phones: Set[str] = set()
        self._setup_logging(log_level)

    def _setup_logging(self, log_level: str):
        """Configure logging."""
        logging.basicConfig(
            level=getattr(logging, log_level),
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('logs/places_api_scraper.log', encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)

    def normalize_phone(self, phone: str) -> Optional[str]:
        """Normalize Saudi phone numbers to +966 format."""
        if not phone:
            return None

        # Remove all non-digit characters except +
        cleaned = re.sub(r'[^\d+]', '', phone)

        # Extract just the digits
        digits = re.sub(r'[^\d]', '', cleaned)

        # Handle different formats
        if digits.startswith('966'):
            # Already has country code
            normalized = '+966' + digits[3:]
        elif digits.startswith('00966'):
            # International format with 00
            normalized = '+966' + digits[5:]
        elif digits.startswith('0') and len(digits) == 10:
            # Local format: 0501234567
            normalized = '+966' + digits[1:]
        elif len(digits) == 9:
            # Local without leading 0: 501234567
            normalized = '+966' + digits
        else:
            # Keep original if format is unclear
            self.logger.warning(f"Unclear phone format: {phone}")
            return phone

        return normalized

    def text_search(self, query: str, location: str = "24.7136,46.6753", radius: int = 50000) -> List[Dict]:
        """
        Perform a text search using Places API.

        Args:
            query: Search query (e.g., "construction companies")
            location: Lat,long of search center (default: Riyadh)
            radius: Search radius in meters (default: 50km)

        Returns:
            List of place IDs
        """
        self.logger.info(f"Searching for: {query}")

        url = f"{self.base_url}/textsearch/json"
        all_places = []
        next_page_token = None

        while True:
            params = {
                'query': query,
                'location': location,
                'radius': radius,
                'key': self.api_key
            }

            if next_page_token:
                params = {
                    'pagetoken': next_page_token,
                    'key': self.api_key
                }
                # Required delay before using next_page_token
                time.sleep(2)

            try:
                response = requests.get(url, params=params)
                response.raise_for_status()
                data = response.json()

                if data['status'] != 'OK' and data['status'] != 'ZERO_RESULTS':
                    self.logger.error(f"API error: {data.get('status')} - {data.get('error_message', 'No error message')}")
                    break

                results = data.get('results', [])
                all_places.extend(results)
                self.logger.info(f"Found {len(results)} results (total: {len(all_places)})")

                # Check for more results
                next_page_token = data.get('next_page_token')
                if not next_page_token:
                    break

            except requests.exceptions.RequestException as e:
                self.logger.error(f"Request failed: {e}")
                break

        return all_places

    def get_place_details(self, place_id: str) -> Optional[Dict]:
        """
        Get detailed information about a place.

        Args:
            place_id: Google Places ID

        Returns:
            Dictionary with place details
        """
        url = f"{self.base_url}/details/json"
        params = {
            'place_id': place_id,
            'fields': 'name,formatted_phone_number,international_phone_number,formatted_address,rating,user_ratings_total,website,geometry,business_status,opening_hours,types,url',
            'key': self.api_key
        }

        try:
            response = requests.get(url, params=params)
            response.raise_for_status()
            data = response.json()

            if data['status'] == 'OK':
                return data['result']
            else:
                self.logger.warning(f"Details request failed: {data.get('status')}")
                return None

        except requests.exceptions.RequestException as e:
            self.logger.error(f"Request failed for place {place_id}: {e}")
            return None

    def extract_data(self, place_basic: Dict, place_details: Optional[Dict]) -> Dict:
        """
        Extract and normalize data from place information.

        Args:
            place_basic: Basic place info from text search
            place_details: Detailed place info from details API

        Returns:
            Dictionary with normalized data
        """
        data = {
            'company_name': place_basic.get('name'),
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
            'place_id': place_basic.get('place_id'),
            'extracted_at': datetime.now().isoformat()
        }

        # Use basic data as fallback
        data['address'] = place_basic.get('formatted_address')
        data['rating'] = place_basic.get('rating')
        data['reviews'] = place_basic.get('user_ratings_total')

        # Get coordinates
        geometry = place_basic.get('geometry', {})
        location = geometry.get('location', {})
        data['latitude'] = location.get('lat')
        data['longitude'] = location.get('lng')

        # Override with detailed data if available
        if place_details:
            data['company_name'] = place_details.get('name', data['company_name'])
            data['address'] = place_details.get('formatted_address', data['address'])
            data['rating'] = place_details.get('rating', data['rating'])
            data['reviews'] = place_details.get('user_ratings_total', data['reviews'])
            data['website'] = place_details.get('website')

            # Try international phone first, then formatted
            phone = place_details.get('international_phone_number') or place_details.get('formatted_phone_number')
            if phone:
                data['phone'] = self.normalize_phone(phone)

            # Update coordinates from details if available
            geometry = place_details.get('geometry', {})
            location = geometry.get('location', {})
            if location:
                data['latitude'] = location.get('lat', data['latitude'])
                data['longitude'] = location.get('lng', data['longitude'])

            # Extract new fields
            data['business_status'] = place_details.get('business_status')
            data['url'] = place_details.get('url')

            # Extract types as comma-separated string
            types = place_details.get('types', [])
            if types:
                data['types'] = ', '.join(types)

            # Extract opening hours as formatted string
            opening_hours = place_details.get('opening_hours', {})
            if opening_hours and opening_hours.get('weekday_text'):
                data['opening_hours'] = ' | '.join(opening_hours['weekday_text'])

        return data

    def run(self, queries: List[str], resume: bool = True) -> None:
        """
        Run the scraper with given search queries.

        Args:
            queries: List of search queries
            resume: Whether to resume from previous state
        """
        state_file = Path("data/places_api_state.json")

        # Load previous state if resuming
        completed_queries = set()
        if resume and state_file.exists():
            try:
                with open(state_file, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                    completed_queries = set(state.get('completed_queries', []))
                    self.seen_phones = set(state.get('seen_phones', []))
                    self.logger.info(f"Resuming: {len(completed_queries)} queries already completed")
            except Exception as e:
                self.logger.warning(f"Could not load state: {e}")

        self.logger.info(f"\n{'='*60}")
        self.logger.info(f"Google Places API Scraper - Riyadh Construction Companies")
        self.logger.info(f"{'='*60}")
        self.logger.info(f"Queries to process: {len([q for q in queries if q not in completed_queries])}")

        for i, query in enumerate(queries, 1):
            if query in completed_queries:
                self.logger.info(f"Skipping query {i}/{len(queries)}: {query} (already completed)")
                continue

            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"Processing query {i}/{len(queries)}: {query}")
            self.logger.info(f"{'='*60}")

            try:
                # Search for places
                places = self.text_search(query)

                # Get details for each place
                for j, place in enumerate(places, 1):
                    place_id = place.get('place_id')
                    name = place.get('name', 'Unknown')

                    self.logger.info(f"Processing {j}/{len(places)}: {name}")

                    # Get detailed information
                    details = self.get_place_details(place_id)

                    # Extract and normalize data
                    data = self.extract_data(place, details)

                    # Check for duplicates
                    phone = data.get('phone')
                    if phone and phone in self.seen_phones:
                        self.logger.info(f"Duplicate found (phone: {phone}), skipping")
                        continue

                    if phone:
                        self.seen_phones.add(phone)

                    self.results.append(data)
                    self.logger.info(f"Added: {data['company_name']}")

                    # Small delay to respect API rate limits
                    time.sleep(0.1)

                # Mark query as completed
                completed_queries.add(query)

                # Save state
                state = {
                    'completed_queries': list(completed_queries),
                    'seen_phones': list(self.seen_phones),
                    'last_updated': datetime.now().isoformat()
                }
                with open(state_file, 'w', encoding='utf-8') as f:
                    json.dump(state, f, indent=2, ensure_ascii=False)

                self.logger.info(f"Query completed. Total unique businesses: {len(self.results)}")

            except Exception as e:
                self.logger.error(f"Error processing query '{query}': {e}")
                import traceback
                self.logger.error(traceback.format_exc())
                continue

        # Save results to CSV
        self.save_to_csv()

    def save_to_csv(self, filename: str = "data/riyadh_catering_clients.csv"):
        """Save results to CSV with proper encoding for Arabic text."""
        if not self.results:
            self.logger.warning("No results to save")
            return

        df = pd.DataFrame(self.results)

        columns = [c for c in config.CSV_COLUMNS if c in df.columns]
        df = df[columns]

        # Save with UTF-8 BOM for Excel compatibility
        df.to_csv(filename, index=False, encoding='utf-8-sig')

        self.logger.info(f"\n{'='*60}")
        self.logger.info(f"Results saved to: {filename}")
        self.logger.info(f"Total businesses: {len(df)}")
        self.logger.info(f"With phone numbers: {df['phone'].notna().sum()}")
        self.logger.info(f"With websites: {df['website'].notna().sum()}")
        self.logger.info(f"With ratings: {df['rating'].notna().sum()}")
        self.logger.info(f"{'='*60}")


def main():
    """Main function to run the scraper."""
    # Load API key from environment variable
    api_key = os.getenv('GOOGLE_PLACES_API_KEY')

    if not api_key:
        print("ERROR: GOOGLE_PLACES_API_KEY environment variable not set")
        print("\nTo set it, run:")
        print("  export GOOGLE_PLACES_API_KEY='your-api-key-here'")
        print("\nOr create a .env file with:")
        print("  GOOGLE_PLACES_API_KEY=your-api-key-here")
        return

    # Search queries - Catering/Central Kitchen potential clients (~1000-1600 businesses)
    queries = [
        # Healthcare - High volume
        'hospitals Riyadh',
        'مستشفيات الرياض',
        'medical centers Riyadh',
        'مراكز طبية الرياض',
        'clinics Riyadh',
        'مستوصفات الرياض',
        'private hospitals Riyadh',

        # Education - Very high volume
        'universities Riyadh',
        'جامعات الرياض',
        'schools Riyadh',
        'مدارس الرياض',
        'colleges Riyadh',
        'كليات الرياض',
        'international schools Riyadh',
        'مدارس عالمية الرياض',
        'training centers Riyadh',
        'مراكز تدريب الرياض',

        # Hospitality - High volume
        'hotels Riyadh',
        'فنادق الرياض',
        'resorts Riyadh',
        'منتجعات الرياض',
        'wedding halls Riyadh',
        'قصور أفراح الرياض',
        'event venues Riyadh',
        'قاعات مناسبات الرياض',
        'banquet halls Riyadh',
        'conference centers Riyadh',
        'مراكز مؤتمرات الرياض',

        # Corporate/Industrial
        'factories Riyadh',
        'مصانع الرياض',
        'industrial companies Riyadh',
        'شركات صناعية الرياض',
        'corporate offices Riyadh',
        'office buildings Riyadh',
        'business parks Riyadh',

        # High-volume facilities
        'labor camps Riyadh',
        'مخيمات عمال الرياض',
        'worker accommodation Riyadh',
        'سكن عمال الرياض',

        # Commercial
        'shopping malls Riyadh',
        'مراكز تسوق الرياض',
        'food courts Riyadh',
        'cafeterias Riyadh',
    ]

    print("="*60)
    print("Google Places API Scraper - Riyadh Catering Clients")
    print("="*60)
    print(f"Queries to process: {len(queries)}")
    for i, q in enumerate(queries, 1):
        print(f"  {i}. {q}")
    print("="*60)

    # Initialize and run scraper
    scraper = GooglePlacesAPIScraper(api_key=api_key, log_level="INFO")
    scraper.run(queries, resume=True)


if __name__ == "__main__":
    main()
