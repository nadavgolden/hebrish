# Hebrish (היבריש)

A Hebrew-English translation system with a React frontend and Python Flask backend, using the Hebrew Academy's dictionary database. The system translates mixed Hebrew-English text (including "Hebrish" - English words written in Hebrew characters) to proper Hebrew using AI-powered term identification and a comprehensive dictionary lookup.

## Project Structure

```
hebrish/
├── backend/              # Python Flask API server
│   ├── api_server.py    # Flask application
│   ├── translator_agent.py  # Translation logic with Gemini AI
│   ├── scraper.py       # Dictionary scraper
│   └── requirements.txt # Python dependencies
│
├── frontend/            # React TypeScript application
│   ├── components/      # React components
│   ├── services/       # API service layer
│   └── package.json    # Node dependencies
│
├── data/                # Dictionary data files
│   └── all_dictionaries.json  # Main dictionary (83K+ terms)
│
├── docker/              # Docker configuration
│   ├── docker-compose.yml
│   ├── Dockerfile.backend
│   ├── Dockerfile.frontend
│   └── nginx.conf
│
└── scripts/             # Utility scripts
    └── convert_dictionary.py
```

## Quick Start with Docker

### Prerequisites
- Docker and Docker Compose installed

### Running

1. **Set the Gemini API key** (choose one method):
   
   **Option A: Using a `.env` file (recommended)**:
   ```bash
   # Create .env file in the project root
   cp .env.example .env
   # Edit .env and add your API key
   ```
   
   **Option B: Using environment variable**:
   ```bash
   export GEMINI_API_KEY=your_api_key_here
   ```

2. **Start the containers**:
   ```bash
   cd docker
   docker-compose up -d --build
   ```

3. **Access the application**:
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:5001

4. **View logs**:
   ```bash
   docker-compose logs -f
   ```

5. **Stop the containers**:
   ```bash
   docker-compose down
   ```

## Development Setup

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Set API key (choose one method):
# Option A: Create .env file in project root (recommended)
# Option B: export GEMINI_API_KEY=your_key

python api_server.py
```

**Note**: For local development, you can use a `.env` file in the project root. The `.env` file is gitignored and won't be committed.

The API will run on http://localhost:5000

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend will run on http://localhost:3000

## API Endpoints

- `GET /api/health` - Health check
- `POST /api/translate` - Translate Hebrew text with English terms
  ```json
  {
    "text": "העברתי לך מהטריאג׳ באג שאני מאמינה ששייך לקפקה io ג׳וב"
  }
  ```
  Returns:
  ```json
  {
    "original": "...",
    "translated": "...",
    "changes": [{"from": "באג", "to": "תֶּקֶל"}]
  }
  ```
- `GET /api/dictionary` - Search dictionary
  - Query params: `search`, `page`, `per_page`

## Dictionary Data

The system uses `data/all_dictionaries.json` which contains:
- 304 dictionaries from the Hebrew Academy
- 83,490+ English-Hebrew term pairs
- Metadata for each dictionary (name, code, genre, keywords, copyright year, URL)

## Features

- **AI-Powered Translation**: Uses Google Gemini 2.5 Flash with function calling to identify and translate English terms and "Hebrish" words (English words written in Hebrew characters) in Hebrew text
- **Function Calling Architecture**: The LLM uses function calling (MCP-like approach) to look up terms in the dictionary, providing full access to all 83K+ terms
- **Context-Aware Translation**: Understands the context/domain of the text and searches in relevant dictionaries to avoid incorrect translations (e.g., "bug" in technology vs. biology)
- **Dictionary Management**: Can list all available dictionaries with metadata and search terms in specific dictionaries
- **Multi-word Phrase Handling**: Identifies and translates multi-word phrases (e.g., "project manager" → "מְנַהֵל מֵיזָם")
- **Hebrew Prefix Preservation**: Preserves Hebrew prefixes (מ, ב, ל, כ, ש) and definite articles (ה) during translation
- **Comprehensive Dictionary**: 83K+ terms from 304 official Hebrew Academy dictionaries
- **Web Interface**: Modern React frontend with dictionary browser
- **RESTful API**: Clean API for integration with other applications
- **Docker Support**: Fully containerized with Docker Compose for easy deployment
- **Logging**: Comprehensive logging for term lookups and translation operations

## How It Works

1. **Text Input**: User provides Hebrew text that may contain English terms or "Hebrish" words
2. **Context Analysis**: The LLM analyzes the context/domain of the text (technology, medicine, law, etc.)
3. **Dictionary Selection**: The LLM can list available dictionaries and identify relevant ones based on genre/keywords
4. **Term Identification**: The LLM identifies foreign terms in the text
5. **Function Calling**: For each identified term, the LLM calls the `lookup_term` function to search in the dictionary (optionally in a specific dictionary by code)
6. **Context-Aware Translation**: The LLM selects the most appropriate translation based on the context and dictionary relevance
7. **Output**: Returns translated text with all foreign terms replaced by proper Hebrew translations

## Technical Details

- **LLM Model**: Google Gemini 2.5 Flash
- **Function Calling**: Uses Gemini's function calling API to provide dictionary lookup capabilities
- **Available Functions**:
  - `lookup_term(term, dictionary_code?)`: Look up a term in the dictionary (optionally in a specific dictionary)
  - `list_dictionaries()`: List all available dictionaries with metadata
- **Dictionary Structure**: Aggregated dictionary with 83K+ terms from 304 specialized dictionaries
- **Translation Strategy**: 
  - First searches in contextually relevant dictionaries
  - Falls back to general dictionary search if not found
  - Can translate from general knowledge if term not in dictionary (but won't invent words)
  - Leaves original term if uncertain

## License

This project uses data from the Hebrew Academy's online dictionaries.
