import httpx
from bs4 import BeautifulSoup
from urllib.parse import quote

async def search_public_username(username: str):
    """
    Searches only publicly indexed pages mentioning an exact username.
    It does not query private databases, phone-number reverse lookup,
    account-registration databases, or attempt to identify a private person.
    """
    term = username.lstrip("@").strip()
    if not term or len(term) > 64 or any(c.isspace() for c in term):
        raise ValueError("Send one username, for example @example")
    url = "https://html.duckduckgo.com/html/?q=" + quote('"' + term + '"')
    headers = {"User-Agent": "Mozilla/5.0 (compatible; PublicUsernameSearch/1.0)"}
    async with httpx.AsyncClient(timeout=15, follow_redirects=True, headers=headers) as client:
        response = await client.get(url)
        response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    for item in soup.select(".result"):
        a = item.select_one(".result__a")
        snippet = item.select_one(".result__snippet")
        if not a:
            continue
        href = a.get("href", "")
        title = a.get_text(" ", strip=True)
        desc = snippet.get_text(" ", strip=True) if snippet else ""
        if href.startswith("http"):
            results.append((title[:180], href, desc[:350]))
        if len(results) >= 8:
            break
    return results
