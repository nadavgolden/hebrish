from flask import Flask, request, jsonify
from flask_cors import CORS
import os

app = Flask(__name__)
CORS(app)  # Enable CORS for React app

# Lazy-load translator to avoid import issues
_translator = None

def get_translator():
    global _translator
    if _translator is None:
        from translator_agent import HebrewTranslatorAgent
        import os
        # Try relative path first (for local development)
        dict_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'all_dictionaries.json')
        # Handle Docker volume mount path
        if not os.path.exists(dict_path):
            dict_path = os.path.join('/app', 'data', 'all_dictionaries.json')
        # Normalize path
        dict_path = os.path.abspath(dict_path)
        _translator = HebrewTranslatorAgent(
            dictionary_file=dict_path,
            api_key=os.getenv('GEMINI_API_KEY')
        )
    return _translator

@app.route('/api/translate', methods=['POST'])
def translate():
    """Translate Hebrew text with English terms to proper Hebrew."""
    try:
        data = request.json
        text = data.get('text', '')
        
        if not text:
            return jsonify({'error': 'No text provided'}), 400
        
        translator = get_translator()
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
        
        return jsonify({
            'original': text,
            'translated': result['translated_text'],
            'changes': changes
        })
    except RuntimeError as e:
        # Handle API configuration errors
        return jsonify({'error': str(e)}), 503
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/dictionary', methods=['GET'])
def get_dictionary():
    """Get dictionary entries (with pagination for large dictionary)."""
    try:
        search = request.args.get('search', '').lower()
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))
        
        # Load dictionary
        import json
        import os
        # Try relative path first (for local development)
        dict_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'all_dictionaries.json')
        # Handle Docker volume mount path
        if not os.path.exists(dict_path):
            dict_path = os.path.join('/app', 'data', 'all_dictionaries.json')
        # Normalize path
        dict_path = os.path.abspath(dict_path)
        with open(dict_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        terms = data['terms']
        
        # Filter if search provided
        if search:
            filtered = {
                k: v for k, v in terms.items()
                if search in k.lower() or any(search in h for h in v)
            }
        else:
            filtered = terms
        
        # Convert to array format
        entries = [
            {'english': eng, 'hebrew': heb[0] if heb else '', 'category': 'General'}
            for eng, heb in filtered.items()
        ]
        
        # Paginate
        start = (page - 1) * per_page
        end = start + per_page
        paginated = entries[start:end]
        
        return jsonify({
            'entries': paginated,
            'total': len(entries),
            'page': page,
            'per_page': per_page,
            'total_pages': (len(entries) + per_page - 1) // per_page
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
