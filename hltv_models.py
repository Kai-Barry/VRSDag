import time
import re
from dataclasses import dataclass, field
from typing import List, Optional
from bs4 import BeautifulSoup

try:
    from curl_cffi import requests
except ImportError:
    import requests # fallback

@dataclass
class Match:
    team1: str
    team2: str
    score1: int
    score2: int
    url: str

@dataclass
class Event:
    name: str              
    url: str               
    start_date: str        
    end_date: str          
    prizepool: str         
    teams: int             
    location: str          
    event_type: str        
    matches: List[Match] = field(default_factory=list)
    vrs_date: Optional[str] = None
    vrs_weight: Optional[int] = None

def get_soup(url: str, delay: int = 1) -> Optional[BeautifulSoup]:
    time.sleep(delay)
    try:
        response = requests.get(url, impersonate="chrome120")
        if response.status_code == 200:
            return BeautifulSoup(response.text, 'html.parser')
        else:
            print(f"FAILED to fetch {url} (Status: {response.status_code})")
            return None
    except Exception as e:
        print(f"Exception fetching {url}: {e}")
        return None

def scrape_event_matches(event_url: str) -> List[Match]:
    matches = []
    
    # Extract event ID to form results URL
    match_id = None
    match_search = re.search(r'/events/(\d+)/', event_url)
    if match_search:
        match_id = match_search.group(1)
    
    if not match_id:
        print("Could not extract event ID from URL to fetch matches.")
        return matches
        
    results_url = f"https://www.hltv.org/results?event={match_id}"
    soup = get_soup(results_url)
    if not soup:
        return matches
        
    for result_con in soup.find_all('div', class_='result-con'):
        a_tag = result_con.find('a', class_='a-reset')
        if not a_tag:
            continue
            
        match_url = "https://www.hltv.org" + a_tag.get('href', '')
        
        team1 = ""
        team2 = ""
        team1_div = result_con.find('div', class_='team1')
        if team1_div:
            t1_name = team1_div.find('div', class_='team')
            if t1_name: team1 = t1_name.text.strip()
            
        team2_div = result_con.find('div', class_='team2')
        if team2_div:
            t2_name = team2_div.find('div', class_='team')
            if t2_name: team2 = t2_name.text.strip()
            
        score1 = 0
        score2 = 0
        score_td = result_con.find('td', class_='result-score')
        if score_td:
            spans = score_td.find_all('span')
            # Extract only spans with a class starting with 'score-'
            score_spans = [s for s in spans if any(c.startswith('score-') for c in s.get('class', []))]
            if len(score_spans) >= 2:
                try:
                    score1 = int(score_spans[0].text.strip())
                    score2 = int(score_spans[1].text.strip())
                except ValueError:
                    pass
        
        matches.append(Match(
            team1=team1,
            team2=team2,
            score1=score1,
            score2=score2,
            url=match_url
        ))
        
    return matches

def scrape_event_details(event_url: str) -> Optional[Event]:
    soup = get_soup(event_url)
    if not soup:
        return None
        
    name = ""
    title_tag = soup.find('h1', class_='event-hub-title')
    if title_tag:
         name = title_tag.text.strip()
         
    start_date = ""
    end_date = ""
    eventdate_td = soup.find('td', class_='eventdate')
    if eventdate_td:
         spans = eventdate_td.find_all('span', attrs={"data-time-format": True})
         if len(spans) > 0:
             start_date = spans[0].text.strip()
         if len(spans) > 1:
             end_date = spans[1].text.strip()
         elif len(spans) == 1:
             end_date = start_date
             
    prizepool = ""
    prizepool_td = soup.find('td', class_='prizepool')
    if prizepool_td:
        prizepool = prizepool_td.text.strip()
        
    teams_count = 0
    teams_td = soup.find('td', class_='teamsNumber')
    if teams_td:
        try:
            teams_count = int(teams_td.text.strip())
        except ValueError:
            pass

    location = ""
    loc_td = soup.find('td', class_='location')
    if loc_td:
        country_span = loc_td.find('span', class_='text-ellipsis')
        if country_span:
            location = country_span.text.strip()
        else:
            location = loc_td.text.strip()
            
    # Try getting event_type from location format "Oceania (Online)"
    event_type = "Unknown"
    if "(" in location and ")" in location:
        event_type = location[location.find("(")+1:location.find(")")]
    elif "LAN" in location.upper():
        event_type = "LAN"
    elif "ONLINE" in location.upper():
        event_type = "Online"
    
    # Parse VRS Date and VRS Weight from the info table headers
    vrs_date = None
    vrs_weight = None
    
    for th in soup.find_all('th'):
        th_text = th.text.strip().lower()
        if 'vrs date' in th_text:
            td = th.find_next_sibling('td')
            if td:
                vrs_date = td.text.strip()
        elif 'vrs weight' in th_text:
            td = th.find_next_sibling('td')
            if td:
                # Remove $ and commas if any, to cast to int
                val_text = "".join(c for c in td.text if c.isdigit())
                if val_text:
                    vrs_weight = int(val_text)

    print(f"Scraped details for: {name}. Now fetching matches...")
    matches = scrape_event_matches(event_url)

    return Event(
        name=name,
        url=event_url,
        start_date=start_date,
        end_date=end_date,
        prizepool=prizepool,
        teams=teams_count,
        location=location,
        event_type=event_type,
        vrs_date=vrs_date,
        vrs_weight=vrs_weight,
        matches=matches
    )
