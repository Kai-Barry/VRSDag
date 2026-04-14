from datetime import datetime, timedelta
import logging
from airflow import DAG
from airflow.operators.python import PythonOperator

# =====================================================================
# IMPORTANT NOTE ON SCRAPING HLTV:
# HLTV.org uses heavy Cloudflare protection to prevent web scraping.
# Standard Python `requests` will likely fail and return a 403 error.
# 
# To make this fully functional, we recommend replacing standard 
# requests with `cloudscraper` or `undetected-chromedriver`.
# Examples are commented out below. You will also need `beautifulsoup4`.
# =====================================================================

from curl_cffi import requests
from bs4 import BeautifulSoup
import csv
import os
import json
import sys
import time

# Ensure models are accessible during Dag execution
sys.path.append('/home/kai/Code/Dag')

DATA_DIR = '/home/kai/Code/Dag/data'
os.makedirs(DATA_DIR, exist_ok=True)

def scrape_hltv_teams(**kwargs):
    logging.info("Starting HLTV Teams Scraper...")
    url = "https://www.hltv.org/ranking/teams"
    
    # --- Utilizing curl_cffi to evade Cloudflare ---
    response = requests.get(url, impersonate='chrome120')
    if response.status_code == 200:
        soup = BeautifulSoup(response.text, 'html.parser')
        with open(os.path.join(DATA_DIR, 'raw_teams.txt'), 'w', encoding='utf-8') as f: f.write(response.text)
        with open(os.path.join(DATA_DIR, 'soup_teams.txt'), 'w', encoding='utf-8') as f: f.write(soup.prettify())
        teams = soup.find_all('div', class_='ranked-team')
        
        output_file = os.path.join(DATA_DIR, 'hltv_teams.csv')
        with open(output_file, mode='w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(['Rank', 'Team Name'])
            
            for index, team in enumerate(teams):
                name_span = team.find('span', class_='name')
                if name_span:
                    writer.writerow([index + 1, name_span.text.strip()])
                    
        logging.info(f"Successfully extracted {len(teams)} teams and saved to {output_file}.")
    else:
        logging.error(f"Failed to fetch Teams. Status Code: {response.status_code}")
    
    logging.info("Teams scraping logic completed.")
    return "teams_data_processed"

def scrape_hltv_vrs_rankings(**kwargs):
    logging.info("Starting HLTV VRS (Valve Regional Standings) Scraper...")
    from datetime import datetime
    
    # Use Airflow's execution date if available, otherwise current local time
    # (data_interval_end gives us the date the job was intended to run)
    dt = kwargs.get('data_interval_end') or datetime.now()
    
    year = dt.strftime('%Y')
    month = dt.strftime('%B').lower()
    day = dt.strftime('%d')
    
    url = f"https://www.hltv.org/valve-ranking/teams/{year}/{month}/{day}"
    
    # --- Utilizing curl_cffi to evade Cloudflare ---
    response = requests.get(url, impersonate='chrome120')
    if response.status_code == 200:
        soup = BeautifulSoup(response.text, 'html.parser')
        with open(os.path.join(DATA_DIR, 'raw_vrs.txt'), 'w', encoding='utf-8') as f: f.write(response.text)
        with open(os.path.join(DATA_DIR, 'soup_vrs.txt'), 'w', encoding='utf-8') as f: f.write(soup.prettify())
        
        output_file = os.path.join(DATA_DIR, 'hltv_vrs.csv')
        with open(output_file, mode='w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(['Status', 'Page Title', 'HTML Length'])
            writer.writerow(['Success', soup.title.string.strip() if soup.title else 'Unknown', len(response.text)])
            
        logging.info(f"Successfully fetched VRS HTML and saved summary to {output_file}.")
    else:
        logging.error(f"Failed to fetch VRS. Status Code: {response.status_code}")
    
    logging.info("VRS scraping logic completed.")
    return "vrs_data_processed"

def scrape_hltv_events(**kwargs):
    logging.info("Starting HLTV Events Scraper...")
    from hltv_models import scrape_event_details
    from dataclasses import asdict
    import re
    
    url = "https://www.hltv.org/events"
    response = requests.get(url, impersonate='chrome120')
    
    if response.status_code == 200:
        soup = BeautifulSoup(response.text, 'html.parser')
        
        event_links = []
        for a in soup.find_all('a', href=True):
            if re.match(r'^/events/\d+/', a['href']):
                full_url = "https://www.hltv.org" + a['href']
                if full_url not in event_links:
                    event_links.append(full_url)
        
        # Limit to the top 5 events to prevent scraping bans
        top_events = event_links[:5]
        logging.info(f"Found {len(event_links)} total event links. Scraping top {len(top_events)}.")
        
        scraped_data = []
        for e_url in top_events:
            try:
                event = scrape_event_details(e_url)
                if event:
                    scraped_data.append(asdict(event))
            except Exception as e:
                logging.error(f"Failed to scrape {e_url}: {e}")
            
            # Short sleep between iterations
            time.sleep(2)
            
        output_file = os.path.join(DATA_DIR, 'hltv_events.json')
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(scraped_data, f, indent=4)
            
        logging.info(f"Successfully serialized {len(scraped_data)} events to {output_file}.")
    else:
        logging.error(f"Failed to fetch Events catalog. Status Code: {response.status_code}")
    
    logging.info("Events scraping logic completed.")
    return "events_data_processed"

default_args = {
    'owner': 'user',
    'retries': 3,
    'retry_delay': timedelta(minutes=5)
}

with DAG(
    dag_id='hltv_statistics_scraper',
    default_args=default_args,
    description='Scrapes HLTV for Teams, VRS Rankings, and Events statistics',
    start_date=datetime(2023, 10, 1), # Update this start date if deploying!
    schedule='@daily',
    catchup=False,
    tags=['hltv', 'scraping', 'esports'],
) as dag:
    
    # Task 1: Scrape Teams
    scrape_teams_task = PythonOperator(
        task_id='scrape_teams',
        python_callable=scrape_hltv_teams,
    )

    # Task 2: Scrape VRS Rankings
    scrape_vrs_task = PythonOperator(
        task_id='scrape_vrs_rankings',
        python_callable=scrape_hltv_vrs_rankings,
    )

    # Task 3: Scrape Events
    scrape_events_task = PythonOperator(
        task_id='scrape_events',
        python_callable=scrape_hltv_events,
    )

    # Define Dependencies
    # Since these are scraping independent pages, they can run concurrently in Airflow!
    [scrape_teams_task, scrape_vrs_task, scrape_events_task]