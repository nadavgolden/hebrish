import aiohttp
import asyncio
from bs4 import BeautifulSoup
import json
import time
from datetime import datetime
from urllib.parse import urljoin, urlparse, parse_qs
from typing import Dict, List, Optional, Tuple

async def get_dictionary_list(session: aiohttp.ClientSession, base_url: str) -> List[str]:
    """
    Fetch the main Millonim page and extract all dictionary links.
    Returns a list of dictionary URLs.
    """
    print(f"Fetching dictionary list from {base_url}...")
    async with session.get(base_url) as resp:
        resp.raise_for_status()
        text = await resp.text()
        soup = BeautifulSoup(text, 'html.parser')
        
        dict_links = []
        links = soup.find_all('a', href=True)
        for link in links:
            href = link.get('href', '')
            if 'ShowMillon' in href:
                full_url = urljoin(base_url, href)
                if full_url not in dict_links:
                    dict_links.append(full_url)
        
        print(f"Found {len(dict_links)} dictionary links")
        return dict_links

async def scrape_dictionary(session: aiohttp.ClientSession, dict_url: str, semaphore: asyncio.Semaphore) -> Tuple[Optional[Dict], Optional[Dict]]:
    """
    Scrape a single dictionary page and extract English -> Hebrew mappings with metadata.
    Returns tuple: (result_dict, error_dict)
    - result_dict: {"metadata": {...}, "terms": {...}} or None if failed
    - error_dict: {"url": "...", "error": "...", "timestamp": "..."} or None if succeeded
    """
    async with semaphore:
        try:
            async with session.get(dict_url) as resp:
                resp.raise_for_status()
                text = await resp.text()
                soup = BeautifulSoup(text, 'html.parser')
                
                metadata = {}
                
                parsed_url = urlparse(dict_url)
                params = parse_qs(parsed_url.query)
                metadata['dictionary_code'] = params.get('KodMillon', [''])[0]
                metadata['dictionary_url'] = dict_url
                
                meta_tags = soup.find_all('meta', itemprop=True)
                for meta in meta_tags:
                    itemprop = meta.get('itemprop')
                    content = meta.get('content')
                    if itemprop and content:
                        if itemprop == 'genre':
                            metadata['genre'] = content
                        elif itemprop == 'keywords':
                            metadata['keywords'] = content
                        elif itemprop == 'copyrightYear':
                            metadata['copyright_year'] = content
                
                script_tag = soup.find('script', type='application/ld+json')
                if script_tag:
                    try:
                        json_data = json.loads(script_tag.string)
                        if isinstance(json_data, list) and len(json_data) > 0:
                            first_entry = json_data[0]
                            publication = first_entry.get('publication', {})
                            if isinstance(publication, dict):
                                metadata['dictionary_name'] = publication.get('name', '')
                                metadata['dictionary_url'] = publication.get('url', dict_url)
                            
                            if 'copyrightYear' in first_entry:
                                metadata['copyright_year'] = first_entry['copyrightYear']
                    except json.JSONDecodeError:
                        pass
                
                terms = {}
                
                if script_tag:
                    try:
                        json_data = json.loads(script_tag.string)
                        if not isinstance(json_data, list):
                            json_data = [json_data]
                        
                        for entry in json_data:
                            if not isinstance(entry, dict):
                                continue
                            
                            heb_term = entry.get('name') or entry.get('headline', '')
                            
                            has_part = entry.get('hasPart', [])
                            if not isinstance(has_part, list):
                                has_part = [has_part]
                            
                            for part in has_part:
                                if isinstance(part, dict):
                                    eng_term = part.get('headline') or part.get('name', '')
                                    if eng_term and heb_term:
                                        eng_terms = [t.strip() for t in eng_term.split(',')]
                                        for eng in eng_terms:
                                            if eng:
                                                if eng not in terms:
                                                    terms[eng] = []
                                                if heb_term not in terms[eng]:
                                                    terms[eng].append(heb_term)
                    except json.JSONDecodeError as e:
                        print(f"Error parsing JSON-LD for {dict_url}: {e}")
                
                result = {
                    'metadata': metadata,
                    'terms': terms
                }
                
                dict_name = metadata.get('dictionary_name', dict_url)
                print(f"✓ Scraped: {dict_name} ({len(terms)} terms)")
                return result, None
                
        except Exception as e:
            error_info = {
                'url': dict_url,
                'error': str(e),
                'error_type': type(e).__name__,
                'timestamp': datetime.now().isoformat()
            }
            print(f"✗ Failed: {dict_url} - {str(e)}")
            return None, error_info

async def scrape_all_dictionaries(dict_urls: List[str], max_concurrent: int = 10) -> Tuple[Dict, List[Dict]]:
    """
    Scrape all dictionaries in parallel.
    Returns tuple: (combined_results, failures)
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
            else:
                result_dict, error_dict = result
                if error_dict:
                    failures.append(error_dict)
                elif result_dict:
                    all_metadata.append(result_dict['metadata'])
                    for eng_word, heb_terms in result_dict['terms'].items():
                        if eng_word not in combined_terms:
                            combined_terms[eng_word] = []
                        for heb_term in heb_terms:
                            if heb_term not in combined_terms[eng_word]:
                                combined_terms[eng_word].append(heb_term)
    
    return combined_terms, failures, all_metadata

async def add_single_dictionary_async(output_file: str, dict_url: str) -> bool:
    """
    Add a single dictionary to an existing JSON file (async version).
    Returns True if successful, False otherwise.
    """
    try:
        with open(output_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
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
            print(f"Failed to add dictionary: {error_dict['error']}")
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return False
        elif result_dict:
            dict_code = result_dict['metadata'].get('dictionary_code', '')
            existing_codes = [m.get('dictionary_code') for m in data['dictionary_metadata']]
            
            if dict_code in existing_codes:
                print(f"Dictionary {dict_code} already exists in the file. Skipping.")
                return False
            
            data['dictionary_metadata'].append(result_dict['metadata'])
            data['metadata']['scraped_dictionaries'] = len(data['dictionary_metadata'])
            
            added_count = 0
            for eng_word, heb_terms in result_dict['terms'].items():
                if eng_word not in data['terms']:
                    data['terms'][eng_word] = []
                for heb_term in heb_terms:
                    if heb_term not in data['terms'][eng_word]:
                        data['terms'][eng_word].append(heb_term)
                        added_count += 1
            
            data['metadata']['total_terms'] = len(data['terms'])
            data['metadata']['last_updated'] = datetime.now().isoformat()
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            print(f"Added {added_count} new terms from {result_dict['metadata'].get('dictionary_name', dict_url)}")
            print(f"Updated {output_file}")
            return True
        return False

def add_single_dictionary(output_file: str, dict_url: str) -> bool:
    """
    Add a single dictionary to an existing JSON file (synchronous wrapper).
    Returns True if successful, False otherwise.
    """
    return asyncio.run(add_single_dictionary_async(output_file, dict_url))

async def main():
    """
    Main function to scrape all dictionaries.
    """
    base_url = "https://terms.hebrew-academy.org.il/Millonim"
    output_file = '../data/all_dictionaries.json'
    
    async with aiohttp.ClientSession() as session:
        dict_urls = await get_dictionary_list(session, base_url)
    
    if not dict_urls:
        print("No dictionaries found!")
        return
    
    print(f"\nScraping {len(dict_urls)} dictionaries in parallel...")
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
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"\n{'='*60}")
    print(f"Scraping complete!")
    print(f"  Total dictionaries: {len(dict_urls)}")
    print(f"  Successfully scraped: {len(all_metadata)}")
    print(f"  Failed: {len(failures)}")
    print(f"  Total unique terms: {len(combined_terms)}")
    print(f"  Time elapsed: {elapsed_time:.2f} seconds")
    print(f"  Results saved to: {output_file}")
    
    if failures:
        print(f"\nFailures saved to {output_file} (see 'failures' key)")
        print("You can retry failed dictionaries using:")
        print("  python scraper.py --add <url>")

if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == '--add' and len(sys.argv) > 2:
        url = sys.argv[2]
        output_file = sys.argv[3] if len(sys.argv) > 3 else '../data/all_dictionaries.json'
        print(f"Adding single dictionary: {url}")
        add_single_dictionary(output_file, url)
    else:
        asyncio.run(main())
