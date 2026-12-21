import requests
from bs4 import BeautifulSoup
from langchain_core.tools import tool

HEADERS = {"User-Agent": "Mozilla/5.0 (Travel Buddy learning project)"}


@tool
def search_web(query: str) -> str:
    """Search the web for travel destinations, hotels, flights, visa info
    or travel deals. Returns titles, snippets and URLs. Use this before
    scrape_page when you don't have a URL yet."""
    try:
        resp = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers=HEADERS,
            timeout=10,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        return f"Search failed: {e}"

    soup = BeautifulSoup(resp.text, "html.parser")
    results = []
    for block in soup.select(".result__body")[:5]:
        title_tag = block.select_one(".result__a")
        snippet_tag = block.select_one(".result__snippet")
        if not title_tag:
            continue
        title = title_tag.get_text(strip=True)
        url = title_tag.get("href", "")
        snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""
        results.append(f"- {title}\n  {snippet}\n  {url}")

    if not results:
        return f"No results found for '{query}'."
    return "\n\n".join(results)


@tool
def scrape_page(url: str) -> str:
    """Fetch a web page by URL and extract its main readable text. Use this
    to read a travel article, hotel page or deal that search_web surfaced,
    e.g. to get prices, dates or itinerary details."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
    except requests.RequestException as e:
        return f"Could not fetch {url}: {e}"

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    chunks = [
        el.get_text(" ", strip=True)
        for el in soup.find_all(["h1", "h2", "h3", "li", "p"])
    ]
    text = "\n".join(c for c in chunks if len(c) > 20)
    return text[:3000] if text else "No readable content found on that page."


@tool
def propose_interest(topic: str, sentiment: str) -> str:
    """Call this when the customer clearly states they LIKE or DISLIKE a
    specific destination, hotel type, or travel style (e.g. beaches, Europe,
    budget hotels), so it can be remembered for future trip planning.
    sentiment must be exactly 'likes' or 'dislikes'.
    IMPORTANT: this requires human approval before anything is saved.
    Do not call any other tool in the same turn as this one."""
    # Never executed: graph.py routes this call to human_review instead.
    return "pending human review"

@tool
def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    """Convert an amount between currencies using current exchange rates.
    Use this when the customer asks about prices in another currency.
    Currency codes are 3 letters, like USD, EUR, EGP, GBP."""
    try:
        resp = requests.get(
            "https://api.frankfurter.app/latest",
            params={"amount": amount, "from": from_currency.upper(), "to": to_currency.upper()},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        return f"Currency conversion failed: {e}"

    if "rates" not in data:
        return f"Could not convert {from_currency} to {to_currency}."
    result = data["rates"][to_currency.upper()]
    return f"{amount} {from_currency.upper()} = {result:.2f} {to_currency.upper()} (date: {data['date']})"


@tool
def get_country_info(country: str) -> str:
    """Get practical travel info about a country: capital, currency,
    languages, timezones and calling code. Use this for general trip planning questions."""
    try:
        resp = requests.get(
            f"https://restcountries.com/v3.1/name/{country}",
            params={"fields": "name,capital,currencies,languages,timezones,idd"},
            timeout=10,
        )
        resp.raise_for_status()
        c = resp.json()[0]
    except (requests.RequestException, IndexError, KeyError) as e:
        return f"Country info lookup failed for '{country}': {e}"

    currencies = ", ".join(f"{v['name']} ({k})" for k, v in c.get("currencies", {}).items())
    languages = ", ".join(c.get("languages", {}).values())
    capital = ", ".join(c.get("capital", []))
    timezones = ", ".join(c.get("timezones", []))
    return (
        f"{c['name']['common']}\n"
        f"Capital: {capital}\n"
        f"Currency: {currencies}\n"
        f"Languages: {languages}\n"
        f"Timezones: {timezones}"
    )


@tool
def get_destination_info(place: str) -> str:
    """Get a short historical and tourism summary about a city or destination
    from Wikipedia. Use this when the customer asks what to see or know about a place."""
    try:
        resp = requests.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{place.replace(' ', '_')}",
            headers=HEADERS,
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        return f"Destination info lookup failed for '{place}': {e}"

    return f"{data.get('title', place)}: {data.get('extract', 'No summary available.')}"
import requests
from langchain_core.tools import tool


@tool
def get_weather(city: str, days: int = 5) -> str:
    """Get the weather forecast for a city to help plan a trip.
    Use this when the customer asks about weather or the best time to visit."""
    try:
        geo = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1},
            timeout=10,
        ).json()
        if not geo.get("results"):
            return f"City '{city}' not found."
        place = geo["results"][0]

        fc = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "timezone": "auto",
                "forecast_days": min(days, 16),
            },
            timeout=10,
        ).json()
    except requests.RequestException as e:
        return f"Weather lookup failed: {e}"

    d = fc["daily"]
    lines = [
        f"{date}: {lo}°C to {hi}°C, rain chance {rain}%"
        for date, lo, hi, rain in zip(
            d["time"],
            d["temperature_2m_min"],
            d["temperature_2m_max"],
            d["precipitation_probability_max"],
        )
    ]
    return f"Forecast for {place['name']}, {place.get('country', '')}:\n" + "\n".join(lines)
SEARCH_TOOLS = [search_web, scrape_page, get_weather, convert_currency, get_country_info, get_destination_info]
ALL_TOOLS = [search_web, scrape_page, get_weather, convert_currency, get_country_info, get_destination_info, propose_interest]