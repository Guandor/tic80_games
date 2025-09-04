import requests
from bs4 import BeautifulSoup
import os
import time
import sys
from pathlib import Path
from urllib.parse import urljoin
from tqdm import tqdm


# --- App location helpers ---
def _app_dir():
    # When packaged with PyInstaller (--onefile), sys.frozen is True and
    # the executable path is sys.executable. Otherwise use this file's directory.
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


# --- Configuration ---
BASE_URL = "https://tic80.com/"
# URL for the "top rated" games category
GAMES_LIST_URL = "https://tic80.com/play?cat=0&sort=2"
# Save downloads next to the executable (or this script when running from source)
DOWNLOAD_DIR = str((_app_dir() / "tic80_games").resolve())
PAGES_TO_SCRAPE = 10
# Delay in seconds between requests to be polite to the server
REQUEST_DELAY = 1


def get_game_page_links(session, num_pages):
    """
    Gathers all individual game page links from the first N pages of the game list,
    preserving the order to maintain ranking.

    Args:
        session: The requests.Session object to use for making requests.
        num_pages: The number of pages to scrape.

    Returns:
        An ordered list of unique URLs to individual game pages.
    """
    game_links = []
    print(f"Collecting game links from the first {num_pages} pages...")

    # The first page has no 'page' query parameter. The UI's "Page 2" corresponds to page=1.
    for page_num in tqdm(range(num_pages), desc="Scraping Pages"):
        if page_num == 0:
            url = GAMES_LIST_URL
        else:
            url = f"{GAMES_LIST_URL}&page={page_num}"

        try:
            response = session.get(url)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")

            game_containers = soup.find_all("div", class_="cart")

            for container in game_containers:
                link_tag = container.find("div", class_="thumbnail").find("a")
                if link_tag and "href" in link_tag.attrs:
                    full_link = urljoin(BASE_URL, link_tag["href"])
                    # --- MODIFICATION ---
                    # Add link only if not already in the list to preserve order and uniqueness
                    if full_link not in game_links:
                        game_links.append(full_link)

            time.sleep(REQUEST_DELAY)

        except requests.exceptions.RequestException as e:
            print(f"\nError fetching page {url}: {e}")
            continue

    # --- MODIFICATION ---
    # Return the ordered list directly
    return game_links


def download_games_from_links(session, game_links, download_dir):
    """
    Visits each game page link and downloads the .tic cartridge file with a ranking prefix.

    Args:
        session: The requests.Session object.
        game_links: An ordered list of URLs to game pages.
        download_dir: The directory where games will be saved.
    """
    if not os.path.exists(download_dir):
        os.makedirs(download_dir)
        print(f"Created directory: {download_dir}")

    print(f"\nFound {len(game_links)} unique games to download.")

    # --- MODIFICATION ---
    # Use enumerate to get the rank (index + 1) for each game link
    for rank, link in enumerate(tqdm(game_links, desc="Downloading Games"), start=1):
        try:
            response = session.get(link)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            download_tag = soup.find("a", string="download cartridge")

            if not download_tag or "href" not in download_tag.attrs:
                tqdm.write(f"Warning: Could not find a download link on {link}")
                continue

            download_url = urljoin(BASE_URL, download_tag["href"])
            original_filename = os.path.basename(download_url)

            # --- MODIFICATION ---
            # Prepend the rank to the filename
            ranked_filename = f"{rank:03d}-{original_filename}"
            filepath = os.path.join(download_dir, ranked_filename)

            if os.path.exists(filepath):
                tqdm.write(f"Skipping '{ranked_filename}', file already exists.")
                continue

            game_response = session.get(download_url, stream=True)
            game_response.raise_for_status()

            with open(filepath, "wb") as f:
                for chunk in game_response.iter_content(chunk_size=8192):
                    f.write(chunk)

            tqdm.write(f"Successfully downloaded '{ranked_filename}'")

            time.sleep(REQUEST_DELAY)

        except requests.exceptions.RequestException as e:
            tqdm.write(f"Error processing game page {link}: {e}")
            continue


def main():
    """Main function to run the scraper."""
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
    )

    game_links = get_game_page_links(session, PAGES_TO_SCRAPE)

    if game_links:
        download_games_from_links(session, game_links, DOWNLOAD_DIR)
        print("\nScraping and downloading complete.")
    else:
        print("\nCould not find any game links. Exiting.")


if __name__ == "__main__":
    main()
