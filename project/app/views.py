from django.shortcuts import render, redirect
from .Lang import graph
from django.contrib.auth.models import auth
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from django.http import HttpResponse
from .models import *
from .forms import CityForm
from PIL import Image as PILImage
import tempfile, os
from dotenv import load_dotenv
import google.generativeai as genai
import requests
from django.core.mail import send_mail
from django.conf import settings
import datetime
import io

from django.contrib.auth.decorators import login_required

# Load environment variables
load_dotenv()

# Get API keys from environment variables
GOOGLE_API_KEY = os.getenv('GOOGLE_API_KEY')
OPENWEATHERMAP_API_KEY = os.getenv('OPENWEATHERMAP_API_KEY')

if not GOOGLE_API_KEY:
    raise ValueError("GOOGLE_API_KEY environment variable is not set")
if not OPENWEATHERMAP_API_KEY:
    raise ValueError("OPENWEATHERMAP_API_KEY environment variable is not set")

# Configure Gemini API
genai.configure(api_key=GOOGLE_API_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")

from django import template
register = template.Library()

def signup(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        re_enter_password = request.POST['password1']
        email = request.POST['email']

        if password == re_enter_password:
            if User.objects.filter(username=username).exists():
                messages.info(request, 'username already exists')
                return redirect('signup')
            if User.objects.filter(email=email).exists():
                messages.info(request, 'email already exists')
                return redirect('signup')
            else:
                user = User.objects.create_user(username=username, email=email, password=password)
                user.save()
                user_login = auth.authenticate(username=username, password=password)
                auth.login(request, user_login)
                return redirect('home')
        else:
            messages.info(request, 'invalid data')
            return redirect('signup')

    return render(request, 'signup.html')

def login(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']

        user = auth.authenticate(username=username, password=password)
        if user is not None:
            auth.login(request, user)
            return redirect('home')
        else:
            messages.info(request, 'username or password not correct')
            return redirect('login')

    return render(request, 'login.html')

def logout(request):
    auth.logout(request)
    return redirect('login')

@login_required(login_url='login')
def upload(request):
    if request.method == 'POST':
        image_file = request.FILES.get('image_upload')
        caption = request.POST.get('caption', '')
        
        try:
            # Read image content directly into BytesIO
            image_content = image_file.read()
            img_stream = io.BytesIO(image_content)

            # Open image for AI processing
            img_for_ai = PILImage.open(img_stream)

            # Call Gemini or your AI model
            prompt = (
                "Inspect this plant image. Identify any visible diseases or issues, "
                "and provide treatment or prevention tips. If the plant looks healthy, say so."
                "Please provide the response in plain text without any formatting, bolding, or special characters."
            )
            response = model.generate_content([img_for_ai, prompt])
            img_for_ai.close()
            img_stream.close()

            diagnosis = response.text.strip()

            return render(request, 'upload.html', {
                'caption': caption,
                'diagnosis': diagnosis,
            })

        except Exception as e:
            # Handle potential errors during image processing or AI call
            messages.error(request, f"Error processing image: {e}")
            return render(request, 'upload.html')

    return render(request, 'upload.html')

@login_required(login_url='login')
def home(request):
    ai_response = ""

    if request.method == 'POST':
        soil_type = request.POST.get('soil_type', '')
        weather = request.POST.get('weather', '')
        location = request.POST.get('location', '')
        
        user_msg = f"""
        Hi, I need a recommendation from you regarding agriculture. I want to grow something, and here are my conditions:

        - Soil type: {soil_type}
        - Weather conditions: {weather}
        - Location: {location}

        Based on this information, could you please recommend a suitable crop or fruit for me to grow?
        
               
        """
        
        # Get the response from LangGraph
        initial_input = {'messages': user_msg}
        thread = {'configurable': {'thread_id': '1'}}

        for event in graph.stream(initial_input, thread, stream_mode='values'):
            message = event['messages'][-1]  # Get the AI response
            ai_response = message.content

        return render(request, 'new_home.html', {'user_msg': user_msg, 'ai_response': ai_response})

    return render(request, 'new_home.html')

@login_required(login_url='login')
def chat(request):
    # Use a single conversation history
    if 'conversation' not in request.session:
        request.session['conversation'] = []

    conversation = request.session['conversation']

    if request.method == 'POST':
        user_msg = request.POST.get('user_msg', '')

        conversation.append({'sender': 'User', 'message': user_msg})

        initial_input = {'messages': [user_msg]}  # Send user input to AI
        thread_data = {'configurable': {'thread_id': '5'}}  # Hardcoded thread
        
        response = graph.stream(initial_input, thread_data, stream_mode='values')

        ai_response = ""
        
        for event in response:
            message = event['messages'][-1]
            if hasattr(message, 'additional_kwargs') and 'tool_calls' in message.additional_kwargs:
                continue
            ai_response = message.content

        if ai_response:
            conversation.append({'sender': 'AI', 'message': ai_response})

        request.session['conversation'] = conversation
        request.session.modified = True  # Ensure session updates

    return render(request, 'chat.html', {'conversation': conversation})


def get_current_weather_data(city):
    """
    Fetches current weather data for a given city from OpenWeatherMap API.
    """
    base_url = 'https://api.openweathermap.org/data/2.5/weather'
    parameters = {
        'q': city,
        'appid': OPENWEATHERMAP_API_KEY,
        'units': 'metric',
    }
    try:
        response = requests.get(base_url, params=parameters)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching current weather data for {city}: {e}")
        return None

def get_forecast_data(city):
    """
    Fetches 5-day/3-hour forecast data for a given city from OpenWeatherMap API.
    """
    base_url = 'https://api.openweathermap.org/data/2.5/forecast'
    parameters = {
        'q': city,
        'appid': OPENWEATHERMAP_API_KEY,
        'units': 'metric',
    }
    try:
        response = requests.get(base_url, params=parameters)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching forecast data for {city}: {e}")
        return None

def send_weather_alert_email(user_email, city_name, alert_type="current", weather_details=None):
    """Send an email alert about rain conditions."""
    subject = f'🌧 Rain Alert for {city_name}'
    
    if alert_type == "current":
        message = f"""
Hello,

We detected that it's currently raining in {city_name}.

Weather Details:
{weather_details if weather_details else 'Current weather conditions show rain.'}

Stay prepared!

Best regards,
AgriCare AI Team
        """
    else:  # future
        message = f"""
Hello,

We detected that rain is predicted for {city_name} in the near future.

Weather Details:
{weather_details if weather_details else 'Weather forecast shows possibility of rain.'}

Stay prepared!

Best regards,
AgriCare AI Team
        """
    
    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[user_email],
            fail_silently=False,
        )
        print(f"Rain alert email sent to {user_email}")
        return True
    except Exception as e:
        print(f"Failed to send email to {user_email}: {str(e)}")
        return False

@login_required(login_url='login')
def weather_alert_view(request):
    city_name = None
    weather_info = {}
    alert_message = None
    user_city_instance = None

    try:
        user_city_instance = UserCity.objects.get(user=request.user)
        city_name = user_city_instance.city
        form = CityForm(instance=user_city_instance)
    except UserCity.DoesNotExist:
        form = CityForm()

    if request.method == 'POST':
        form = CityForm(request.POST, instance=user_city_instance)
        if form.is_valid():
            user_city = form.save(commit=False)
            user_city.user = request.user
            user_city.save()
            city_name = user_city.city
            alert_message = f"City '{city_name}' saved successfully!"
        else:
            alert_message = "Error saving city. Please check the form."
            city_name = request.POST.get('city_name', '').strip()

    if city_name:
        current_weather_data = get_current_weather_data(city_name)
        
        if current_weather_data:
            main_weather = current_weather_data.get('weather', [{}])[0].get('main')
            description = current_weather_data.get('weather', [{}])[0].get('description')
            temperature = current_weather_data.get('main', {}).get('temp')
            feels_like = current_weather_data.get('main', {}).get('feels_like')
            humidity = current_weather_data.get('main', {}).get('humidity')

            weather_info = {
                'city': current_weather_data.get('name'),
                'country': current_weather_data.get('sys', {}).get('country'),
                'main_weather': main_weather,
                'description': description.capitalize() if description else 'N/A',
                'temperature': temperature,
                'feels_like': feels_like,
                'humidity': humidity,
            }

            weather_details = (
                f"Temperature: {temperature}°C\n"
                f"Feels like: {feels_like}°C\n"
                f"Humidity: {humidity}%\n"
                f"Conditions: {description.capitalize() if description else 'N/A'}"
            )

            if main_weather and 'rain' in main_weather.lower():
                current_rain_message = f"Rain Alert for {city_name}: It's raining currently!"
                print(f"[UI] {current_rain_message}")
                alert_message = current_rain_message
                
                # Send email for current rain
                if request.user.email:
                    send_weather_alert_email(
                        user_email=request.user.email,
                        city_name=city_name,
                        alert_type="current",
                        weather_details=weather_details
                    )
            else:
                current_rain_message = f"No current rain in {city_name}."
                if not alert_message or "saved successfully" in alert_message.lower():
                    alert_message = current_rain_message

        forecast_data = get_forecast_data(city_name)
        if forecast_data and 'list' in forecast_data:
            rain_predicted_in_future = False
            forecast_details = []
            
            for forecast_item in forecast_data['list']:
                if 'weather' in forecast_item and forecast_item['weather']:
                    weather_condition = forecast_item['weather'][0].get('main', '').lower()
                    if 'rain' in weather_condition or \
                       'drizzle' in weather_condition or \
                       'thunderstorm' in weather_condition:
                        rain_predicted_in_future = True
                        forecast_details.append(
                            f"Time: {datetime.datetime.fromtimestamp(forecast_item['dt']).strftime('%Y-%m-%d %H:%M')}\n"
                            f"Condition: {forecast_item['weather'][0].get('description', '').capitalize()}"
                        )

            if rain_predicted_in_future:
                future_rain_message = f"Rain Alert for {city_name}: Rain is predicted in the near future!"
                print(f"[UI] {future_rain_message}")
                
                # Send email for predicted rain
                if request.user.email:
                    send_weather_alert_email(
                        user_email=request.user.email,
                        city_name=city_name,
                        alert_type="future",
                        weather_details="\n".join(forecast_details)
                    )
                
                if alert_message and "currently" in alert_message:
                    alert_message += " Rain is also predicted in the near future!"
                elif alert_message and "No current rain" in alert_message:
                    alert_message = future_rain_message
                elif not alert_message or "saved successfully" in alert_message.lower():
                     alert_message = future_rain_message

        if not alert_message or "No current rain" in alert_message and not rain_predicted_in_future:
            if current_weather_data or forecast_data:
                alert_message = f"Weather data retrieved for {city_name}. No specific rain alerts for now."
            elif not current_weather_data and not forecast_data:
                alert_message = f"Could not retrieve any weather data for '{city_name}'. Please check the city name."

    elif request.method == 'GET' and not city_name:
        alert_message = "Please enter and save a city name to get weather alerts."

    return render(request, 'weather_alert.html', {
        'form': form,
        'city_name': city_name,
        'weather_info': weather_info,
        'alert_message': alert_message,
    })

