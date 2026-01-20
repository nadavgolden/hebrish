import aiohttp
import asyncio
from bs4 import BeautifulSoup
import json
import time
import os
import logging
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse, parse_qs
from typing import Dict, List, Optional, Tuple

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

def extract_dictionary_code(url: str) -> str:
    """Extract dictionary code from URL."""
    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    return params.get('KodMillon', [''])[0]

def parse_json_ld(script_content: str) -> Tuple[Dict, Dict]:
    """
    Parse JSON-LD script tag to extract metadata and terms.
    Returns (metadata, terms_dict).
    """
    metadata = {}
    terms = {}
    
    try:
        json_data = json.loads(script_content)
        if not isinstance(json_data, list):
            json_data = [json_data]
        
        for entry in json_data:
            if not isinstance(entry, dict):
                continue
            
            # Extract metadata from first entry
            if not metadata.get('dictionary_name'):
                publication = entry.get('publication', {})
                if isinstance(publication, dict):
                    metadata['dictionary_name'] = publication.get('name', '')
                    metadata['dictionary_url'] = publication.get('url', '')
                
                if 'copyrightYear' in entry:
                    metadata['copyright_year'] = entry['copyrightYear']
            
            # Extract terms
            heb_term = entry.get('name') or entry.get('headline', '')
            has_part = entry.get('hasPart', [])
            if not isinstance(has_part, list):
                has_part = [has_part]
            
            for part in has_part:
                if isinstance(part, dict):
                    eng_term = part.get('headline') or part.get('name', '')
                    if eng_term and heb_term:
                        for eng in [t.strip() for t in eng_term.split(',') if t.strip()]:
                            if eng not in terms:
                                terms[eng] = []
                            if heb_term not in terms[eng]:
                                terms[eng].append(heb_term)
    except json.JSONDecodeError:
        pass
    
    return metadata, terms

def extract_metadata_from_html(soup: BeautifulSoup, dict_url: str) -> Dict:
    """Extract metadata from HTML meta tags."""
    metadata = {
        'dictionary_code': extract_dictionary_code(dict_url),
        'dictionary_url': dict_url
    }
    
    for meta in soup.find_all('meta', itemprop=True):
        itemprop = meta.get('itemprop')
        content = meta.get('content')
        if not (itemprop and content):
            continue
        
        if itemprop == 'genre':
            metadata['genre'] = content
        elif itemprop == 'keywords':
            metadata['keywords'] = content
        elif itemprop == 'copyrightYear':
            metadata['copyright_year'] = content
    
    return metadata

def create_translation_obj(hebrew: str, dictionary_code: str) -> Dict:
    """Create a translation object with hebrew and dictionary_code."""
    return {'hebrew': hebrew, 'dictionary_code': dictionary_code}

async def get_dictionary_list(session: aiohttp.ClientSession, base_url: str) -> List[str]:
    """Fetch the main Millonim page and extract all dictionary links."""
    logger.info(f"Fetching dictionary list from {base_url}")
    async with session.get(base_url) as resp:
        resp.raise_for_status()
        soup = BeautifulSoup(await resp.text(), 'html.parser')
        
        dict_links = set()
        for link in soup.find_all('a', href=True):
            href = link.get('href', '')
            if 'ShowMillon' in href:
                dict_links.add(urljoin(base_url, href))
        
        logger.info(f"Found {len(dict_links)} dictionary links")
        return list(dict_links)

async def scrape_dictionary(session: aiohttp.ClientSession, dict_url: str, semaphore: asyncio.Semaphore) -> Tuple[Optional[Dict], Optional[Dict]]:
    """
    Scrape a single dictionary page and extract English -> Hebrew mappings with metadata.
    Returns tuple: (result_dict, error_dict)
    """
    async with semaphore:
        try:
            async with session.get(dict_url) as resp:
                resp.raise_for_status()
                soup = BeautifulSoup(await resp.text(), 'html.parser')
            
            metadata = extract_metadata_from_html(soup, dict_url)
            
            script_tag = soup.find('script', type='application/ld+json')
            if script_tag:
                json_metadata, terms = parse_json_ld(script_tag.string)
                metadata.update(json_metadata)
            else:
                terms = {}
            
            dict_name = metadata.get('dictionary_name', dict_url)
            logger.info(f"Scraped: {dict_name} ({len(terms)} terms)")
            
            return {'metadata': metadata, 'terms': terms}, None
            
        except Exception as e:
            error_info = {
                'url': dict_url,
                'error': str(e),
                'error_type': type(e).__name__,
                'timestamp': datetime.now().isoformat()
            }
            logger.error(f"Failed to scrape {dict_url}: {e}", exc_info=True)
            return None, error_info

async def scrape_all_dictionaries(dict_urls: List[str], max_concurrent: int = 10) -> Tuple[Dict, List[Dict], List[Dict]]:
    """
    Scrape all dictionaries in parallel.
    Returns tuple: (combined_terms, failures, all_metadata)
    """
    semaphore = asyncio.Semaphore(max_concurrent)
    combined_terms = {}
    all_metadata = []
    failures = []
    
    async with aiohttp.ClientSession() as session:
        tasks = [scrape_dictionary(session, url, semaphore) for url in dict_urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, Exception):
                failures.append({
                    'url': 'unknown',
                    'error': str(result),
                    'error_type': type(result).__name__,
                    'timestamp': datetime.now().isoformat()
                })
                continue
            
            result_dict, error_dict = result
            if error_dict:
                failures.append(error_dict)
            elif result_dict:
                all_metadata.append(result_dict['metadata'])
                dict_code = result_dict['metadata'].get('dictionary_code', '')
                
                for eng_word, heb_terms in result_dict['terms'].items():
                    normalized_word = eng_word.lower().strip()
                    if normalized_word not in combined_terms:
                        combined_terms[normalized_word] = []
                    
                    seen = {(t['hebrew'], t['dictionary_code']) for t in combined_terms[normalized_word]}
                    for heb_term in heb_terms:
                        if (heb_term, dict_code) not in seen:
                            combined_terms[normalized_word].append(create_translation_obj(heb_term, dict_code))
                            seen.add((heb_term, dict_code))
    
    return combined_terms, failures, all_metadata

def convert_old_format(data: Dict) -> Dict:
    """Convert old format (list of strings) to new format (list of dicts)."""
    if not data.get('terms'):
        return data
    
    sample_term = next(iter(data['terms'].values()))
    if not sample_term or not isinstance(sample_term[0], str):
        return data
    
    logger.info("Converting old format to new format")
    term_dictionaries = data.get('term_dictionaries', {})
    converted_terms = {}
    
    for eng_term, heb_list in data['terms'].items():
        normalized = eng_term.lower().strip()
        dict_codes = term_dictionaries.get(normalized, [])
        seen = set()
        converted_translations = []
        
        for heb in heb_list:
            for dict_code in (dict_codes if dict_codes else [None]):
                key = (heb, dict_code)
                if key not in seen:
                    seen.add(key)
                    converted_translations.append(create_translation_obj(heb, dict_code))
        
        converted_terms[eng_term] = converted_translations
    
    data['terms'] = converted_terms
    data.pop('term_dictionaries', None)
    return data

async def add_single_dictionary_async(output_file: str, dict_url: str) -> bool:
    """Add a single dictionary to an existing JSON file."""
    try:
        with open(output_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        data = convert_old_format(data)
    except FileNotFoundError:
        data = {
            'metadata': {
                'total_dictionaries': 0,
                'scraped_dictionaries': 0,
                'failed_dictionaries': 0,
                'total_terms': 0,
                'last_updated': datetime.now().isoformat()
            },
            'terms': {},
            'failures': [],
            'dictionary_metadata': []
        }
    
    async with aiohttp.ClientSession() as session:
        semaphore = asyncio.Semaphore(1)
        result_dict, error_dict = await scrape_dictionary(session, dict_url, semaphore)
    
    if error_dict:
        data['failures'].append(error_dict)
        data['metadata']['failed_dictionaries'] = len(data['failures'])
        logger.error(f"Failed to add dictionary: {error_dict['error']}")
        Path(output_file).parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return False
    
    if not result_dict:
        return False
    
    dict_code = result_dict['metadata'].get('dictionary_code', '')
    existing_codes = {m.get('dictionary_code') for m in data['dictionary_metadata']}
    
    if dict_code in existing_codes:
        logger.warning(f"Dictionary {dict_code} already exists in the file. Skipping.")
        return False
    
    data['dictionary_metadata'].append(result_dict['metadata'])
    data['metadata']['scraped_dictionaries'] = len(data['dictionary_metadata'])
    data.pop('term_dictionaries', None)
    
    added_count = 0
    seen_global = {(t['hebrew'], t['dictionary_code']) 
                   for translations in data['terms'].values() 
                   for t in translations}
    
    for eng_word, heb_terms in result_dict['terms'].items():
        normalized_word = eng_word.lower().strip()
        if normalized_word not in data['terms']:
            data['terms'][normalized_word] = []
        
        seen_local = {(t['hebrew'], t['dictionary_code']) for t in data['terms'][normalized_word]}
        for heb_term in heb_terms:
            key = (heb_term, dict_code)
            if key not in seen_local and key not in seen_global:
                data['terms'][normalized_word].append(create_translation_obj(heb_term, dict_code))
                seen_local.add(key)
                seen_global.add(key)
                added_count += 1
    
    data['metadata']['total_terms'] = len(data['terms'])
    data['metadata']['last_updated'] = datetime.now().isoformat()
    
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    dict_name = result_dict['metadata'].get('dictionary_name', dict_url)
    logger.info(f"Added {added_count} new terms from {dict_name}")
    logger.info(f"Updated {output_file}")
    return True

def add_single_dictionary(output_file: str, dict_url: str) -> bool:
    """Synchronous wrapper for add_single_dictionary_async."""
    return asyncio.run(add_single_dictionary_async(output_file, dict_url))

def filter_dictionaries_by_codes(all_urls: List[str], codes: List[str]) -> List[str]:
    """Filter dictionary URLs to only those matching the given codes."""
    codes_set = set(codes)
    return [url for url in all_urls if extract_dictionary_code(url) in codes_set]

async def main(dict_codes: Optional[List[str]] = None, output_file: str = '../data/all_dictionaries.json'):
    """Main function to scrape dictionaries."""
    base_url = "https://terms.hebrew-academy.org.il/Millonim"
    
    async with aiohttp.ClientSession() as session:
        all_dict_urls = await get_dictionary_list(session, base_url)
    
    if not all_dict_urls:
        logger.error("No dictionaries found!")
        return
    
    dict_urls = filter_dictionaries_by_codes(all_dict_urls, dict_codes) if dict_codes else all_dict_urls
    
    if dict_codes and not dict_urls:
        logger.error(f"No dictionaries found matching codes: {dict_codes}")
        return
    
    if dict_codes:
        logger.info(f"Filtering to {len(dict_urls)} dictionaries (codes: {', '.join(dict_codes)})")
    
    logger.info(f"Scraping {len(dict_urls)} dictionaries in parallel...")
    start_time = time.time()
    
    combined_terms, failures, all_metadata = await scrape_all_dictionaries(dict_urls, max_concurrent=10)
    
    elapsed_time = time.time() - start_time
    
    result = {
        'metadata': {
            'total_dictionaries': len(dict_urls),
            'scraped_dictionaries': len(all_metadata),
            'failed_dictionaries': len(failures),
            'total_terms': len(combined_terms),
            'scrape_timestamp': datetime.now().isoformat(),
            'scrape_duration_seconds': round(elapsed_time, 2)
        },
        'terms': combined_terms,
        'failures': failures,
        'dictionary_metadata': all_metadata
    }
    
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    logger.info("=" * 60)
    logger.info("Scraping complete!")
    logger.info(f"  Total dictionaries: {len(dict_urls)}")
    logger.info(f"  Successfully scraped: {len(all_metadata)}")
    logger.info(f"  Failed: {len(failures)}")
    logger.info(f"  Total unique terms: {len(combined_terms)}")
    logger.info(f"  Time elapsed: {elapsed_time:.2f} seconds")
    logger.info(f"  Results saved to: {os.path.abspath(output_file)}")
    
    if failures:
        logger.warning(f"Failures saved to {output_file} (see 'failures' key)")
        logger.info("You can retry failed dictionaries using:")
        logger.info("  python scraper.py --add <url> --output <file>")

async def list_dictionaries():
    """List all available dictionaries."""
    base_url = "https://terms.hebrew-academy.org.il/Millonim"
    
    logger.info("Fetching dictionary list...")
    async with aiohttp.ClientSession() as session:
        dict_urls = await get_dictionary_list(session, base_url)
    
    if not dict_urls:
        logger.error("No dictionaries found!")
        return
    
    dictionaries = [(extract_dictionary_code(url), url) for url in dict_urls]
    dictionaries.sort(key=lambda x: int(x[0]) if x[0].isdigit() else 999999)
    
    print(f"\nFound {len(dictionaries)} dictionaries:\n")
    print(f"{'Code':<8} {'URL'}")
    print("-" * 80)
    for code, url in dictionaries:
        print(f"{code:<8} {url}")

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Scrape Hebrew Academy dictionaries',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List all available dictionaries
  python scraper.py --list --output /dev/null
  
  # Scrape all dictionaries
  python scraper.py --output data/all_dictionaries.json
  
  # Scrape specific dictionaries by code
  python scraper.py --dicts 207 81 10 --output data/test.json
  
  # Add a single dictionary to existing file
  python scraper.py --add <url> --output data/all_dictionaries.json
        """
    )
    
    parser.add_argument('--list', action='store_true', help='List all available dictionaries')
    parser.add_argument('--dicts', nargs='+', metavar='CODE', help='Dictionary codes to scrape')
    parser.add_argument('--add', metavar='URL', help='Add a single dictionary from URL')
    parser.add_argument('--output', required=True, metavar='FILE', help='Output file path')
    parser.add_argument('--log-level', default='INFO', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
                       help='Set the logging level (default: INFO)')
    
    args = parser.parse_args()
    
    # Set logging level
    logging.getLogger().setLevel(getattr(logging, args.log_level))
    
    if args.list:
        asyncio.run(list_dictionaries())
    elif args.add:
        logger.info(f"Adding single dictionary: {args.add}")
        add_single_dictionary(args.output, args.add)
    elif args.dicts:
        logger.info(f"Scraping specific dictionaries: {args.dicts}")
        asyncio.run(main(dict_codes=args.dicts, output_file=args.output))
    else:
        logger.info("Scraping all dictionaries")
        asyncio.run(main(output_file=args.output))
