from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import logging

app = Flask(__name__)
CORS(app)  # Enable CORS for React app

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# Dictionary file path - computed once at module load
DICTIONARY_PATH = '/app/data/all_dictionaries.json'

# Lazy-load translator to avoid import issues
_translator = None
_dictionary_data = None

def get_dictionary_data():
    """Load dictionary data once and cache it for reuse."""
    global _dictionary_data
    if _dictionary_data is None:
        import json
        with open(DICTIONARY_PATH, 'r', encoding='utf-8') as f:
            _dictionary_data = json.load(f)
    return _dictionary_data

def get_translator():
    global _translator
    if _translator is None:
        logger.info("Initializing translator agent")
        from translator_agent import HebrewTranslatorAgent
        _translator = HebrewTranslatorAgent(
            dictionary_file=DICTIONARY_PATH,
            api_key=os.getenv('GEMINI_API_KEY')
        )
        logger.info("Translator agent initialized")
    return _translator

@app.route('/api/translate', methods=['POST'])
def translate():
    """Translate Hebrew text with English terms to proper Hebrew."""
    try:
        data = request.json
        text = data.get('text', '')
        text_len = len(text) if text else 0
        logger.info(f"Translation request: text_len={text_len}")
        
        if not text:
            logger.warning("Translation request with empty text")
            return jsonify({'error': 'No text provided'}), 400
        
        translator = get_translator()
        logger.debug(f"Starting translation for text: {text[:50]}...")
        result = translator.translate_with_details(text)
        
        # Format response to match React app's expected format
        changes = []
        for trans in result.get('translations', []):
            # Include Hebrish form if available
            from_term = trans.get('hebrew_form') or trans['english']
            changes.append({
                'from': from_term,
                'to': trans['hebrew']
            })
        
        translations_count = len(result.get('translations', []))
        not_found_count = len(result.get('not_found', []))
        logger.info(f"Translation complete: {translations_count} translated, {not_found_count} not found")
        
        return jsonify({
            'original': text,
            'translated': result['translated_text'],
            'changes': changes
        })
    except RuntimeError as e:
        logger.error(f"Translation RuntimeError: {e}")
        return jsonify({'error': str(e)}), 503
    except Exception as e:
        logger.error(f"Translation error: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@app.route('/api/dictionary', methods=['GET'])
def get_dictionary():
    """Get dictionary entries (with pagination for large dictionary)."""
    try:
        search = request.args.get('search', '').lower()
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))
        logger.info(f"Dictionary search: search='{search}', page={page}, per_page={per_page}")
        
        # Load dictionary (cached)
        data = get_dictionary_data()
        terms = data['terms']
        
        # Filter if search provided
        if search:
            filtered = {
                k: v for k, v in terms.items()
                if search in k.lower() or any(
                    search in trans.get('hebrew', '') if isinstance(trans, dict) else search in str(trans)
                    for trans in v
                )
            }
            logger.debug(f"Search filtered {len(filtered)} terms from {len(terms)} total")
        else:
            filtered = terms
        
        # Convert to array format
        # Handle both old format (list of strings) and new format (list of dicts)
        entries = []
        for eng, translations in filtered.items():
            if translations:
                # New format: list of dicts with 'hebrew' and 'dictionary_code'
                if isinstance(translations[0], dict):
                    first_translation = translations[0].get('hebrew', '')
                else:
                    # Old format: list of strings (backward compatibility)
                    first_translation = translations[0] if isinstance(translations[0], str) else ''
            else:
                first_translation = ''
            
            entries.append({
                'english': eng,
                'hebrew': first_translation,
                'category': 'General'
            })
        
        # Paginate
        start = (page - 1) * per_page
        end = start + per_page
        paginated = entries[start:end]
        
        logger.info(f"Dictionary search result: {len(paginated)} entries on page {page} of {(len(entries) + per_page - 1) // per_page}")
        
        return jsonify({
            'entries': paginated,
            'total': len(entries),
            'page': page,
            'per_page': per_page,
            'total_pages': (len(entries) + per_page - 1) // per_page
        })
    except Exception as e:
        logger.error(f"Dictionary search error: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@app.route('/api/dictionary/term/<term>', methods=['GET'])
def get_term_details(term):
    """Get detailed information about a specific term."""
    try:
        from urllib.parse import quote
        
        logger.info(f"Term details request: term='{term}'")
        
        # Load dictionary (cached)
        data = get_dictionary_data()
        terms = data['terms']
        dictionary_metadata = data.get('dictionary_metadata', [])
        
        # Normalize term for lookup
        normalized_term = term.lower().strip()
        
        # Check if term exists
        if normalized_term not in terms:
            logger.warning(f"Term not found: '{term}' (normalized: '{normalized_term}')")
            return jsonify({'error': 'Term not found'}), 404
        
        translations = terms[normalized_term]
        
        # Extract Hebrew translations and dictionary codes from the new structure
        hebrew_translations = []
        dict_codes_set = set()
        
        # Handle both old format (list of strings) and new format (list of dicts)
        for trans in translations:
            if isinstance(trans, dict):
                # New format: dict with 'hebrew' and 'dictionary_code'
                hebrew = trans.get('hebrew', '')
                dict_code = trans.get('dictionary_code')
                if hebrew:
                    hebrew_translations.append(hebrew)
                if dict_code:
                    dict_codes_set.add(dict_code)
            else:
                # Old format: just a string (backward compatibility)
                hebrew_translations.append(trans)
        
        # Remove duplicate Hebrew translations while preserving order
        seen_hebrew = set()
        unique_hebrew = []
        for heb in hebrew_translations:
            if heb not in seen_hebrew:
                seen_hebrew.add(heb)
                unique_hebrew.append(heb)
        hebrew_translations = unique_hebrew
        
        # Construct search URL for Hebrew Academy website
        search_url = f"https://terms.hebrew-academy.org.il/Millonim?SearchTerm={quote(term)}"
        
        # Find which dictionaries contain this term using dictionary codes from translations
        dictionaries = []
        dict_metadata_map = {d.get('dictionary_code', ''): d for d in dictionary_metadata}
        
        for dict_code in dict_codes_set:
            if dict_code in dict_metadata_map:
                dict_info = dict_metadata_map[dict_code]
                dictionaries.append({
                    'code': dict_code,
                    'name': dict_info.get('dictionary_name', ''),
                    'url': dict_info.get('dictionary_url', ''),
                    'genre': dict_info.get('genre', ''),
                    'keywords': dict_info.get('keywords', '')
                })
        
        logger.info(f"Term details: '{term}' found in {len(dictionaries)} dictionaries, {len(hebrew_translations)} translations")
        
        return jsonify({
            'term': term,
            'normalized_term': normalized_term,
            'hebrew_translations': hebrew_translations,
            'dictionaries': dictionaries,
            'total_dictionaries': len(dictionaries),
            'search_url': search_url
        })
    except Exception as e:
        logger.error(f"Term details error: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
