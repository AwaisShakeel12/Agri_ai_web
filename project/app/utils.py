import requests
from django.conf import settings

def get_forecast_weather_data(city):
    """
    Fetches 5-day / 3-hour forecast data for a given city from OpenWeatherMap API.
    """
    base_url = 'https://api.openweathermap.org/data/2.5/forecast'
    parameters = {
        'q': city,
        'appid': settings.OPENWEATHERMAP_API_KEY,
        'units': 'metric', # Get temperature in Celsius
    }
    try:
        response = requests.get(base_url, params=parameters)
        response.raise_for_status() # Raise HTTPError for bad responses (4xx or 5xx)
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching forecast weather data for {city}: {e}")
        return None

def check_for_rain_prediction(city):
    """
    Checks if rain is predicted in the next 7 days for a given city.
    (OpenWeatherMap's free tier offers 5-day/3-hour forecast, so we'll check within that)
    """
    
    forecast_data = get_forecast_weather_data(city)
    print('running after 1min')
    if forecast_data:
        for item in forecast_data['list']:
            # 'weather' is a list of weather conditions, we look for 'rain' in description or main
            for weather_condition in item['weather']:
                if 'rain' in weather_condition['description'].lower() or \
                   'rain' in weather_condition['main'].lower():
                    # You can add more sophisticated checks here, e.g., probability of precipitation
                    return True # Rain predicted!
    return False







