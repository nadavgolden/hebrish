import json
import re
import logging
from typing import Dict, List, Optional, Tuple, Any
import os

from google import genai
from google.genai import types

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


class HebrewTranslatorAgent:
    """
    AI agent that translates English terms and Hebrish (transliterated) words in Hebrew text 
    to proper Hebrew translations using the Academy dictionary.
    
    Uses Google Gemini with function calling to look up terms in the dictionary.
    """
    
    MODEL_NAME = 'gemini-2.5-flash'
    MAX_FUNCTION_CALL_ITERATIONS = 10
    
    def __init__(self, dictionary_file: str = 'all_dictionaries.json', api_key: Optional[str] = None):
        """
        Initialize the translator agent.
        
        Args:
            dictionary_file: Path to the JSON file with dictionary terms
            api_key: Google Gemini API key (or set GEMINI_API_KEY env var)
        """
        self.dictionary_file = dictionary_file
        self.dictionary, self.dictionary_metadata = self._load_dictionary(dictionary_file)
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is required. Set it as an environment variable or pass it to __init__.")
        
        try:
            self.client = genai.Client(api_key=self.api_key)
            self.client_available = True
            logger.info("Gemini client initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Gemini client: {e}")
            raise RuntimeError(f"Failed to initialize Gemini client: {e}")
    
    def _load_dictionary(self, dictionary_file: str) -> Tuple[Dict[str, List[str]], List[Dict]]:
        """Load the dictionary from JSON file."""
        try:
            with open(dictionary_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                terms_raw = data.get('terms', {})
                metadata = data.get('dictionary_metadata', [])
                
                # Convert new format (list of dicts) to old format (list of strings) for compatibility
                # The translator agent expects List[str] of Hebrew translations
                terms = {}
                for eng_term, translations in terms_raw.items():
                    hebrew_list = []
                    for trans in translations:
                        if isinstance(trans, dict):
                            # New format: extract Hebrew from dict
                            hebrew = trans.get('hebrew', '')
                            if hebrew:
                                hebrew_list.append(hebrew)
                        else:
                            # Old format: already a string (backward compatibility)
                            hebrew_list.append(trans)
                    # Remove duplicates while preserving order
                    seen = set()
                    unique_hebrew = []
                    for heb in hebrew_list:
                        if heb not in seen:
                            seen.add(heb)
                            unique_hebrew.append(heb)
                    terms[eng_term] = unique_hebrew
                
                logger.info(f"Loaded dictionary with {len(terms)} terms from {len(metadata)} dictionaries")
                return terms, metadata
        except FileNotFoundError:
            logger.warning(f"Dictionary file {dictionary_file} not found.")
            return {}, []
        except Exception as e:
            logger.error(f"Error loading dictionary: {e}")
            return {}, []
    
    def _list_dictionaries(self) -> Dict[str, Any]:
        """
        List all available dictionaries with their metadata.
        Called by the LLM via function calling.
        
        Returns:
            Dict with 'dictionaries' (list of dict metadata)
        """
        logger.info("Listing all available dictionaries")
        return {
            'dictionaries': self.dictionary_metadata,
            'total': len(self.dictionary_metadata)
        }
    
    def _lookup_single_term(self, term: str, dictionary_code: Optional[str] = None) -> Dict[str, Any]:
        """
        Look up a single term in the dictionary.
        
        Args:
            term: English term to look up (case-insensitive, normalized)
            dictionary_code: Optional dictionary code to search in specific dictionary.
        
        Returns:
            Dict with 'found' (bool), 'translations' (list), 'term' (str), and optionally 'dictionary_info'
        """
        # Normalize the term
        normalized = term.lower().strip()
        
        # Direct lookup
        if normalized in self.dictionary:
            translations = self.dictionary[normalized]
            result = {'found': True, 'translations': translations, 'term': normalized}
            
            # If dictionary_code specified, add relevant dictionary info
            if dictionary_code:
                dict_info = next((d for d in self.dictionary_metadata if d.get('dictionary_code') == dictionary_code), None)
                if dict_info:
                    result['dictionary_info'] = dict_info
            
            logger.debug(f"Found term '{term}' (normalized: '{normalized}'): {len(translations)} translations")
            return result
        
        # Case-insensitive search
        for key, value in self.dictionary.items():
            if normalized == key.lower():
                result = {'found': True, 'translations': value, 'term': key}
                
                # If dictionary_code specified, add relevant dictionary info
                if dictionary_code:
                    dict_info = next((d for d in self.dictionary_metadata if d.get('dictionary_code') == dictionary_code), None)
                    if dict_info:
                        result['dictionary_info'] = dict_info
                
                logger.debug(f"Found term '{term}' (case-insensitive match: '{key}'): {len(value)} translations")
                return result
        
        logger.debug(f"Term not found: '{term}' (normalized: '{normalized}')")
        return {'found': False, 'translations': [], 'term': term}
    
    def _lookup_terms(self, terms: List[str], dictionary_code: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Look up one or more terms in the dictionary. Called by the LLM via function calling.
        
        Args:
            terms: List of English terms to look up
            dictionary_code: Optional dictionary code to search in specific dictionary.
                           Note: Since terms are aggregated, this searches all dictionaries
                           but can help identify relevant dictionaries by genre/keywords.
        
        Returns:
            List of dicts, each with 'found' (bool), 'translations' (list), 'term' (str)
        """
        if len(terms) == 1:
            logger.info(f"Looking up term: '{terms[0]}'" + (f" in dictionary {dictionary_code}" if dictionary_code else ""))
        else:
            logger.info(f"Batch lookup: {len(terms)} terms" + (f" in dictionary {dictionary_code}" if dictionary_code else ""))
        
        results = [self._lookup_single_term(t, dictionary_code) for t in terms]
        found_count = sum(1 for r in results if r.get('found'))
        
        if len(terms) == 1:
            if results[0].get('found'):
                logger.info(f"Found term '{terms[0]}': {len(results[0].get('translations', []))} translations")
            else:
                logger.warning(f"Term not found: '{terms[0]}'")
        else:
            logger.info(f"Batch lookup complete: {found_count}/{len(terms)} terms found")
        
        return results
    
    def _create_tool_definition(self) -> types.Tool:
        """Create the function calling tool definitions for dictionary operations."""
        return types.Tool(
            function_declarations=[
                types.FunctionDeclaration(
                    name="lookup_terms",
                    description="Look up one or more English terms in the Hebrew Academy dictionary. Returns a dictionary with 'results' key containing an array of lookup results. Each result has 'found' (bool), 'translations' (array), and 'term' (string). For efficiency, look up multiple terms at once when possible.",
                    parameters=types.Schema(
                        type="object",
                        properties={
                            "terms": types.Schema(
                                type="array",
                                items=types.Schema(type="string"),
                                description="Array of English terms to look up (e.g., ['bug'] for single term, ['bug', 'project manager', 'regression'] for multiple). For Hebrish words, provide the English equivalent."
                            ),
                            "dictionary_code": types.Schema(
                                type="string",
                                description="Optional: Dictionary code to search in a specific dictionary. Use list_dictionaries to see available codes."
                            )
                        },
                        required=["terms"]
                    )
                ),
                types.FunctionDeclaration(
                    name="list_dictionaries",
                    description="List all available dictionaries with their metadata (name, code, genre, keywords, copyright year, URL).",
                    parameters=types.Schema(
                        type="object",
                        properties={},
                        required=[]
                    )
                )
            ]
        )
    
    def _create_system_instruction(self) -> str:
        """Create the system instruction for the LLM."""
        return """אתה מומחה להנגשת השפה העברית. תפקידך לקבל טקסט בעברית המכיל מונחים לועזיים (באנגלית או "עברית" - מילים באנגלית הכתובות באותיות עבריות) ולהמיר את כל המונחים הלועזיים למונחים עבריים תקניים.

יש לך גישה לכל המילון המלא (83,000+ מונחים מ-304 מילונים) דרך הפונקציות הבאות:
- lookup_terms: חפש מונח או מספר מונחים במילון (העבר מערך של מונחים לחיפוש יעיל). ניתן לציין dictionary_code לחיפוש במילון ספציפי
- list_dictionaries: רשימת כל המילונים הזמינים עם המטא-דאטה שלהם (שם, קוד, ז'אנר, מילות מפתח, שנת זכויות, URL)

**חשוב מאוד - הבנת הקונטקסט:**
- אותו מונח באנגלית יכול להיות מתורגם בצורה שונה בהתאם להקשר (למשל: "bug" במחשבים = "תקל", "bug" בביולוגיה = "חרק")
- לפני חיפוש מונח, נסה להבין את הקונטקסט והתחום של הטקסט (טכנולוגיה, רפואה, משפטים, וכו')
- השתמש ב-list_dictionaries כדי למצוא מילונים רלוונטיים לפי ז'אנר ומילות מפתח
- העדף לחפש מונחים במילונים הרלוונטיים לתחום הטקסט (למשל: מונח טכנולוגי במילון טכנולוגיית המידע)
- אם מונח נמצא בכמה מילונים, בחר את התרגום מהמילון הרלוונטי ביותר לקונטקסט

הנחיות:
1. זהה את הקונטקסט והתחום של הטקסט (טכנולוגיה, רפואה, משפטים, כלכלה, וכו')
2. אם צריך, קרא ל-list_dictionaries כדי למצוא מילונים רלוונטיים לתחום
3. זהה מונחים באנגלית (אותיות לטיניות) ומילים "עברית" (תעתיק באותיות עבריות כמו "באג", "ג'וב", "פרוג׳קט מנג׳ר", "הריגרשן", "טסטינג")
4. עבור כל מונח שזיהית, חפש אותו במילון הרלוונטי לתחום הטקסט (השתמש ב-dictionary_code). **לחיסכון בזמן ובשיחות API, חפש מספר מונחים יחד באמצעות lookup_terms עם מערך של מונחים**
5. אם מונח נמצא במילון, החלף אותו בתרגום העברי מהמילון הרלוונטי
4. אם מונח לא נמצא במילון:
   - נסה לחפש וריאציות של המילה (למשל: יחיד/רבים, צורות פועל/שם עצם, וריאציות כתיב נפוצות)
   - אם עדיין לא נמצא, נסה לתרגם את המילה מהידע הכללי שלך על השפה העברית
   - **חשוב מאוד**: אל תמציא מילים שלא קיימות. השתמש רק במילים עבריות אמיתיות ותקניות שאתה יודע בוודאות
   - אם אינך בטוח בתרגום, השאר את המילה המקורית כפי שהיא
5. שמור על המבנה המקורי של הפסקה, על סימני הפיסוק ועל המשמעות המדויקת
6. עבור מילים "עברית" עם קידומות (מ, ב, ל, כ, ש), שמור על הקידומת (לדוגמה: "מהריגרשן" → "מהתסוגה")
7. עבור ביטויים מרובי מילים (כמו "פרוג׳קט מנג׳ר"), זהה אותם כביטוי אחד ותרגם אותם יחד

החזר תשובה בפורמט JSON:
{
  "translated": "הטקסט החדש עם המונחים המעוברתים",
  "changes": [{"from": "באג", "to": "תֶּקֶל", "english_term": "bug"}]
}"""
    
    def _handle_function_call(self, function_call, messages: List) -> bool:
        """
        Handle a function call from the LLM.
        
        Returns:
            True if function was handled, False otherwise
        """
        if function_call.name == "lookup_terms":
            terms = function_call.args.get("terms", [])
            if not isinstance(terms, list):
                terms = [terms]
            dictionary_code = function_call.args.get("dictionary_code")
            term_display = f"[{len(terms)} terms]" if len(terms) > 1 else f"'{terms[0]}'"
            logger.info(f"LLM function call: lookup_terms({term_display}" + (f", dict={dictionary_code}" if dictionary_code else "") + ")")
            
            lookup_result = self._lookup_terms(terms, dictionary_code)
            found_count = sum(1 for r in lookup_result if r.get('found'))
            if len(terms) > 1:
                logger.debug(f"Batch lookup result: {found_count}/{len(lookup_result)} terms found")
            else:
                logger.debug(f"Lookup result: found={lookup_result[0].get('found')}, translations_count={len(lookup_result[0].get('translations', []))}")
            
            # Wrap list result in dict for FunctionResponse (API expects dict, not list)
            response_dict = {'results': lookup_result}
            
            # Add function call and response to conversation
            messages.append(types.Content(
                role="model",
                parts=[types.Part(function_call=function_call)]
            ))
            messages.append(types.Content(
                role="user",
                parts=[types.Part(function_response=types.FunctionResponse(
                    name="lookup_terms",
                    response=response_dict
                ))]
            ))
            return True
        
        elif function_call.name == "list_dictionaries":
            logger.info("LLM function call: list_dictionaries()")
            
            dict_list_result = self._list_dictionaries()
            logger.debug(f"List dictionaries result: {dict_list_result.get('total', 0)} dictionaries")
            
            # Add function call and response to conversation
            messages.append(types.Content(
                role="model",
                parts=[types.Part(function_call=function_call)]
            ))
            messages.append(types.Content(
                role="user",
                parts=[types.Part(function_response=types.FunctionResponse(
                    name="list_dictionaries",
                    response=dict_list_result
                ))]
            ))
            return True
        
        return False
    
    def _extract_text_from_response(self, response) -> Optional[str]:
        """Extract text from Gemini response."""
        if not response.candidates or not response.candidates[0].content.parts:
            return None
        
        part = response.candidates[0].content.parts[0]
        
        # Check for function call first
        if hasattr(part, 'function_call') and part.function_call:
            return None
        
        # Extract text
        if hasattr(part, 'text') and part.text:
            return part.text.strip()
        
        # Fallback: try response.text
        if hasattr(response, 'text'):
            return response.text.strip()
        
        return None
    
    def _parse_json_response(self, text: str) -> Dict:
        """Parse JSON from response text, handling markdown code blocks."""
        # Remove markdown code blocks if present
        had_markdown = text.startswith('```')
        if had_markdown:
            text = re.sub(r'^```(?:json)?\s*', '', text)
            text = re.sub(r'\s*```$', '', text)
            logger.debug("Removed markdown code blocks from response")
        
        # Extract JSON object
        json_match = re.search(r'\{.*\}', text, re.DOTALL)
        if json_match:
            text = json_match.group(0)
        
        try:
            parsed = json.loads(text)
            logger.debug(f"JSON parsed successfully: has_translated={'translated' in parsed}, changes_count={len(parsed.get('changes', []))}")
            return parsed
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON: {e}")
            logger.debug(f"Response text (first 200 chars): {text[:200]}...")
            raise RuntimeError("Failed to parse Gemini JSON response. Please try again.")
    
    def _translate_directly(self, text: str, show_original: bool = True) -> Dict:
        """
        Translate text using Gemini with function calling to look up terms.
        
        Args:
            text: Text to translate
            show_original: If True, show original term when translation not found
        
        Returns:
            Dict with 'translated' and 'changes' keys
        """
        if not self.client_available:
            raise RuntimeError("Gemini API is not available.")
        
        logger.info(f"Starting translation: text_len={len(text)}")
        tool = self._create_tool_definition()
        system_instruction = self._create_system_instruction()
        prompt = f"""טקסט לתרגום:
{text}

החזר רק JSON, ללא markdown, ללא הסברים."""

        messages = [types.Content(role="user", parts=[types.Part(text=prompt)])]
        
        for iteration in range(self.MAX_FUNCTION_CALL_ITERATIONS):
            try:
                logger.debug(f"Gemini API call: iteration={iteration+1}/{self.MAX_FUNCTION_CALL_ITERATIONS}")
                response = self.client.models.generate_content(
                    model=self.MODEL_NAME,
                    contents=messages,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=0.1,
                        top_p=0.95,
                        top_k=40,
                        tools=[tool],
                    )
                )
                
                # Check for function call
                if response.candidates and response.candidates[0].content.parts:
                    part = response.candidates[0].content.parts[0]
                    if hasattr(part, 'function_call') and part.function_call:
                        func_name = part.function_call.name if hasattr(part.function_call, 'name') else 'unknown'
                        logger.debug(f"Function call detected: {func_name}")
                        if self._handle_function_call(part.function_call, messages):
                            continue  # Continue loop to get next response
                
                # Extract text response
                result_text = self._extract_text_from_response(response)
                if result_text:
                    logger.debug(f"Translation complete after {iteration+1} iterations")
                    parsed = self._parse_json_response(result_text)
                    changes_count = len(parsed.get('changes', []))
                    logger.info(f"Translation result: {changes_count} changes identified")
                    return parsed
                
            except Exception as e:
                logger.error(f"Error in translation iteration {iteration+1}: {e}")
                raise RuntimeError(f"Failed to translate: {e}")
        
        logger.error(f"Translation failed: max iterations ({self.MAX_FUNCTION_CALL_ITERATIONS}) reached")
        raise RuntimeError(f"Maximum function calling iterations ({self.MAX_FUNCTION_CALL_ITERATIONS}) reached")
    
    def translate_text(self, text: str, show_original: bool = True) -> str:
        """
        Translate English terms in Hebrew text to proper Hebrew translations.
        
        Args:
            text: Input text with mixed Hebrew and English
            show_original: If True, show original English term when no translation found
        
        Returns:
            Translated text with Hebrew terms
        """
        result = self._translate_directly(text, show_original)
        return result.get('translated', text)
    
    def translate_with_details(self, text: str) -> Dict:
        """
        Translate text and return detailed information about translations.
        
        Returns:
            Dict with 'translated_text', 'translations', 'not_found', 'total_terms_found', etc.
        """
        result = self._translate_directly(text, show_original=True)
        
        translations = []
        not_found = []
        
        for change in result.get('changes', []):
            change_data = {
                'english': change.get('english_term', change.get('from', '')),
                'context': '',
                'hebrew_form': change.get('from') if any('\u0590' <= c <= '\u05FF' for c in change.get('from', '')) else None
            }
            
            if change.get('to') and '(כי אין במילון' not in change.get('to', ''):
                translations.append({
                    **change_data,
                    'hebrew': change['to'],
                    'all_options': [change['to']]
                })
            else:
                not_found.append(change_data)
        
        result_summary = {
            'translated_text': result.get('translated', text),
            'translations': translations,
            'not_found': not_found,
            'total_terms_found': len(result.get('changes', [])),
            'translated': len(translations),
            'missing': len(not_found)
        }
        
        logger.info(f"Translation summary: {result_summary['translated']}/{result_summary['total_terms_found']} terms translated, {result_summary['missing']} not found")
        return result_summary


def main():
    """Example usage."""
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python translator_agent.py <text>")
        print("Example: python translator_agent.py 'העברתי לך מהטריאג׳ באג שאני מאמינה ששייך לקפקה io ג׳וב'")
        sys.exit(1)
    
    text = ' '.join(sys.argv[1:])
    
    try:
        agent = HebrewTranslatorAgent()
    except Exception as e:
        print(f"\nError: {e}\n")
        sys.exit(1)
    
    print(f"Original text: {text}\n")
    
    result = agent.translate_with_details(text)
    
    print(f"Translated text: {result['translated_text']}\n")
    print(f"Found {result['total_terms_found']} English terms")
    print(f"  Translated: {result['translated']}")
    print(f"  Not found in dictionary: {result['missing']}\n")
    
    if result['translations']:
        print("Translations used:")
        for t in result['translations']:
            print(f"  {t['english']} → {t['hebrew']}")
    
    if result['not_found']:
        print("\nTerms not found in dictionary:")
        for t in result['not_found']:
            print(f"  {t['english']}")


if __name__ == '__main__':
    main()
