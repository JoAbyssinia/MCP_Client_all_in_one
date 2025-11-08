# MCP Client

This project is an MCP (Model Context Protocol) client for interacting with MCP servers and Google Gemini GenAI.

## Features
- Connects to multiple MCP servers (Python, Java, Node.js, Docker)
- Processes user queries using Google Gemini GenAI
- Supports tool invocation and summarization
- Interactive chat loop for user interaction

## Requirements
- Python 3.8+
- `mcp` library
- `google-genai` library
- `python-dotenv` for environment variable management

## Setup
1. Clone the repository.
2. Install dependencies:
   ```bash
   uv add mcp google-genai python-dotenv
   ```
3. Create a `.env` file with the following variables:
   ```env
   WEATHER_SERVER=<path-to-weather-server>
   WEATHER_JAVA_SERVER=<path-to-weather-java-server>
   WIKIPEDIA_SERVER=<Docker-Wikipedia-MCP-server>
   ```

## Usage
Run the client:
```bash
uv run client.py
```

You will be prompted to enter queries. Type `quit` to exit.

## Author
Yohannes Yimam

---
