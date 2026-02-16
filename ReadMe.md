# AI-Driven Test Case Generation System

An AI-powered MVP system that generates structured test cases from requirements using multi-agent architecture.

## Features

- **Multi-Agent Architecture**: Requirement Parser, Scenario Generator, Test Case Generator, and Validation Agent
- **Structured Output**: JSON and CSV export with Pydantic validation
- **Coverage Analysis**: Automatic requirement coverage calculation
- **Streamlit UI**: Clean interface for text/file input and test case visualization
- **JIRA Integration**: Stub module for future JIRA ticket integration

## Prerequisites

- Python 3.11.9
- Virtual environment (recommended)

## Setup Instructions

### 1. Clone or Create Project Directory
```bash
mkdir ai_test_case_generator
cd ai_test_case_generator
```

### 2. Create Virtual Environment
```bash
python3.11 -m venv venv
```

### 3. Activate Virtual Environment

**Linux/Mac:**
```bash
source venv/bin/activate
```

**Windows:**
```bash
venv\Scripts\activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
```

### 5. Configure Environment Variables
```bash
cp .env.example .env
```

Edit `.env` and add your API keys:
- `OPENAI_API_KEY`: Your OpenAI API key
- `JIRA_BASE_URL`: Your JIRA instance URL (optional)
- `JIRA_EMAIL`: Your JIRA email (optional)
- `JIRA_API_TOKEN`: Your JIRA API token (optional)
- `MODEL_NAME`: OpenAI model name (default: gpt-4o-mini)

## How to Run

### Start the Streamlit UI
```bash
python app.py
```

Or directly:
```bash
streamlit run frontend/streamlit_ui.py
```

The application will open in your browser at `http://localhost:8501`

## Usage Workflow

1. **Input Requirements**: Enter requirement text manually or upload a file (.txt, .docx, .pdf)
2. **Generate Test Cases**: Click "Generate Test Cases" button
3. **View Results**: 
   - Coverage percentage
   - Number of test cases generated
   - Expandable test case details
4. **Export**: Download results as JSON or CSV

## Project Structure
```
agents/          - Multi-agent system components
integrations/    - External service integrations (JIRA)
models/          - Pydantic data models and schemas
utils/           - Utility functions (export, logging)
frontend/        - Streamlit UI components
samples/         - Sample requirement files
```

## Architecture

The system uses a multi-agent approach:

1. **Requirement Parser Agent**: Extracts structured information from requirements
2. **Scenario Generator Agent**: Creates test scenarios from parsed requirements
3. **Test Case Generator Agent**: Generates detailed test cases
4. **Validation Agent**: Validates, deduplicates, and calculates coverage

## Future Enhancements

- Full JIRA integration implementation
- Additional export formats
- Test case templates
- Batch processing
- API endpoint exposure

## License

MIT License
