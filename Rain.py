import requests
import json
from datetime import datetime
import os


# --- CONFIGURATION ---
# List of up to 5 locations you want to monitor
LOCATIONS = [
    {"name": "Benderbrook, Tim60", "lat": 43.32052, "lon": -80.74811},
    {"name": "Veldale", "lat": 43.08508, "lon": -80.55638},
    {"name": "Wecker", "lat": 42.33086, "lon": -82.23731},
    {"name": "Peters", "lat": 42.77365, "lon": -80.52903},
    {"name": "Lang", "lat": 44.22697, "lon": -81.28896}
]

# Slack webhook URL loaded from environment variable
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL")
if not SLACK_WEBHOOK_URL:
    raise ValueError("SLACK_WEBHOOK_URL must be set in the environment")
# ---------------------

def check_rain_for_location(loc):
    """
    Fetches the 24-hour forecast for a location.
    Guaranteed not to crash the main loop if an API or network error occurs.
    """
    name = loc["name"]
    lat = loc["lat"]
    lon = loc["lon"]
    
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=rain&forecast_days=1"
    
    try:
        # 10-second timeout prevents the script from hanging forever if the API is down
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        hourly_data = data.get("hourly", {})
        times = hourly_data.get("time", [])
        rain_forecast = hourly_data.get("rain", [])
        
        rainy_hours = []
        for t, rain_amount in zip(times, rain_forecast):
            if rain_amount > 0:
                clean_time = datetime.fromisoformat(t).strftime("%I:%M %p")
                rainy_hours.append(f"  • *{clean_time}*: {rain_amount} mm")
        
        if rainy_hours:
            return "\n".join(rainy_hours)
        return None # No rain
        
    except requests.exceptions.RequestException as e:
        # Network issues, timeouts, or 4xx/5xx HTTP errors caught safely
        print(f"⚠️ Network/API error checking {name}: {e}")
        return f"  • _Error: Could not retrieve weather data right now._"
    except Exception as e:
        # Catch-all for unexpected payload structures or parsing issues
        print(f"⚠️ Unexpected error parsing data for {name}: {e}")
        return f"  • _Error: Failed to parse weather data._"

def send_combined_slack_alert(webhook_url, rainy_locations):
    """Sends a unified block-style alert to Slack."""
    # Base structure of a Slack Block kit message
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "Daily Morning Weather Report",
                "emoji": True
            }
        },
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"Checked on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}"
                }
            ]
        },
        {"type": "divider"}
    ]
    
    # Build sections for each rainy location dynamically
    for loc_name, schedule in rainy_locations.items():
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"📍 *{loc_name}*\n{schedule}"
            }
        })
        
    payload = {"blocks": blocks}
    
    try:
        response = requests.post(
            webhook_url, 
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
            timeout=10
        )
        if response.status_code == 200:
            print("Alert successfully sent to Slack!")
        else:
            print(f"Slack API error: {response.status_code}, {response.text}")
    except Exception as e:
        print(f"🚨 Failed to communicate with Slack: {e}")

if __name__ == "__main__":
    print("Starting weather check for all locations...")
    daily_report_summary = {}
    
    for location in LOCATIONS:
        print(f"Checking {location['name']}...")
        rain_schedule = check_rain_for_location(location)
        
        # If rain is coming (or an error string was returned), log it for the summary
        if rain_schedule:
            daily_report_summary[location["name"]] = rain_schedule
        else:
            #if no rain was detected, mark it as clear skies
            daily_report_summary[location["name"]] = "*Status:* Clear skies expected. No rain forecasted in the next 24 hours."
            
    # Send one clean, consolidated alert if any locations have issues/rain
    if daily_report_summary:
        print("Generating summary and sending Slack notification...")
        send_combined_slack_alert(SLACK_WEBHOOK_URL, daily_report_summary)
    