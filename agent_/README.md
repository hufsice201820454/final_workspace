# AI Logistics Startup Discovery Pipeline

This project is a pipeline for discovering and evaluating AI logistics startups using LangGraph.

## Directory Structure

- `data/`: Placeholder for startup PDF documents.
- `agents/`: Contains the agent modules for different evaluation criteria.
- `prompts/`: Contains prompt templates for the AI agents.
- `outputs/`: Placeholder for saving evaluation results.
- `common/`: Contains shared code such as schemas, settings, utility functions, and API clients.
- `app.py`: The main execution script for the pipeline.

## How to Run

1.  Navigate to the `agent_` directory.

2.  Install the required dependencies:
    ```bash
    pip install langgraph-core openai python-dotenv requests
    ```

3.  Create a `.env` file in the `agent_` directory and add your API keys:
    ```
    TAVILY_API_KEY="your_tavily_api_key"
    OPENAI_API_KEY="your_openai_api_key"
    ```

4.  Run the main application:
    ```bash
    python app.py
    ```
