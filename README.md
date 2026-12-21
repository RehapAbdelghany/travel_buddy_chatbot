# ✈️ Travel Buddy

A travel assistant chatbot built with **LangGraph**, **Google Gemini**, and **Streamlit**. It searches the web, pulls live data from free public APIs (weather, currency, country info, destination summaries), and remembers each customer's travel preferences in **PostgreSQL**, with a human approval step before anything is saved.

Built as a hands-on project to learn the core LangGraph concepts: state and reducers, short-term and long-term memory, human-in-the-loop, and tool calling.

## ✨ Features

- **Tool-using agent**: the LLM decides when to search the web, read a page, or call a travel API.
- **Live travel data** (all free, no API key needed except Gemini):
  - Weather forecasts for any city (Open-Meteo)
  - Currency conversion using ECB reference rates (Frankfurter)
  - Country facts: capital, currency, languages, timezones (REST Countries)
  - Destination summaries from Wikipedia
  - Web search (DuckDuckGo) and page reading (BeautifulSoup)
- **Long-term memory**: customer likes and dislikes are stored in PostgreSQL and persist across conversations and restarts.
- **Short-term memory**: each chat thread keeps its own history, stored in PostgreSQL.
- **Human-in-the-loop**: when a customer states a preference, the graph pauses and asks for approval before saving it.
- **Multi-customer support**: each customer ID has an isolated memory.
- **Two interfaces**: a Streamlit web app and a terminal CLI.

## 🧱 Architecture

```
START -> agent -> (route) -> tools -----> agent
                     |
                     +-> human_review --> agent
                     |
                     +-> END
```

- **`agent`**: calls the LLM with the system prompt and the customer's saved preferences.
- **`tools`**: executes read-only tools and returns results to the agent.
- **`human_review`**: calls `interrupt()` to pause for approval before calling `propose_interest`, then writes to long-term memory.

## 🗂️ Project Structure

| File | Purpose |
|---|---|
| `app.py` | Streamlit UI with the chat, sidebar memory view, and approval buttons |
| `cli.py` | Terminal version of the same flow |
| `graph.py` | LangGraph state machine: nodes, routing, and system prompt |
| `state.py` | Graph state definition with `add_messages` and a custom `append_unique` reducer |
| `tools.py` | All tools: web search, page scraping, weather, currency, country info, destination info, and the `propose_interest` approval tool |
| `memory.py` | Read and write customer preferences |
| `db.py` | PostgreSQL connection pool, `PostgresStore` (long-term), and `PostgresSaver` (short-term) |
| `config.py` | LLM configuration (Google Gemini) |
| `util.py` | Helper to extract text from Gemini's content blocks |

## 🚀 Getting Started

### Prerequisites

- Python 3.10+
- PostgreSQL 14+ (tested with 16)
- A free Google AI Studio API key: https://aistudio.google.com/apikey

### 1. Clone and install

```bash
git clone https://github.com/<your-username>/travel-buddy.git
cd travel-buddy
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Create the database

In pgAdmin or psql, create a database:

```sql
CREATE DATABASE travel_buddy;
```

The tables are created automatically on first run.

### 3. Configure environment variables

Copy the example file and fill in your values:

```bash
cp .env.example .env
```

`.env` contents:

```env
GOOGLE_API_KEY=your_google_ai_studio_key
DATABASE_URI=postgresql://postgres:your_password@localhost:5432/travel_buddy
```

> ⚠️ Never commit `.env` to GitHub. Make sure it's listed in `.gitignore`.

### 4. Run

**Web UI (recommended):**

```bash
streamlit run app.py
```

**Terminal:**

```bash
python cli.py
```

## 💬 Try It

1. Ask: *"What's the weather in Hurghada for the next 5 days?"*
2. Ask: *"How much is 500 USD in EGP?"*
3. Ask: *"Tell me about Petra in Jordan, what should I see there?"*
4. Say: *"I really like Japan."* The bot pauses and asks you to approve saving it.
5. Approve, then check the sidebar. The preference is now saved.
6. Click **New conversation**. The chat resets, but the preference remains.
7. Change the **Customer id** to another name. That customer starts with an empty memory.

## 🛠️ Tools

| Tool | Source | Type |
|---|---|---|
| `search_web` | DuckDuckGo HTML results | Read-only |
| `scrape_page` | Any public web page | Read-only |
| `get_weather` | Open-Meteo | Read-only |
| `convert_currency` | Frankfurter (ECB rates) | Read-only |
| `get_country_info` | REST Countries | Read-only |
| `get_destination_info` | Wikipedia REST API | Read-only |
| `propose_interest` | Saves a preference to PostgreSQL | **Requires human approval** |

Read-only tools run immediately. Any tool that changes data goes through the `human_review` node.

## 🧠 Concepts Demonstrated

| Concept | Where |
|---|---|
| Messages and reducers | `state.py` (`add_messages`, custom `append_unique`) |
| Short-term memory | `db.py` (`PostgresSaver`), scoped by `thread_id` |
| Long-term memory | `db.py` (`PostgresStore`), scoped by `(user_id, "preferences")` |
| Human-in-the-loop | `graph.py` (`interrupt()`), `app.py` / `cli.py` (`Command(resume=...)`) |
| Tool calling | `tools.py`, `graph.py` (`bind_tools`, `ToolNode`) |

## 🗺️ Roadmap

- [ ] Flight and hotel search (Amadeus or SerpAPI)
- [ ] Travel advisory lookup from official government sources
- [ ] Let the customer edit a preference before approving it
- [ ] Docker setup for PostgreSQL
- [ ] Tests for each tool

## 📄 License

MIT
