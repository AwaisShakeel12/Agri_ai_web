from django.core.management.base import BaseCommand
from django.conf import settings
from app.models import User, UserCity
from app.views import get_forecast_data
import datetime
import time
from django.core.mail import send_mail

class Command(BaseCommand):
    help = 'Checks for rain predictions for saved user cities every minute and sends alerts.'

    def send_rain_alert_email(self, user_email, city_name, prediction_time, weather_description):
        """Send an email alert about predicted rain."""
        subject = f'🌧 Rain Alert for {city_name}'
        message = f"""
Hello,

We detected that rain is predicted for {city_name}.

Details:
- Predicted Time: {prediction_time.strftime('%Y-%m-%d %H:%M')}
- Weather Condition: {weather_description}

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
            self.stdout.write(
                self.style.SUCCESS(f"Rain alert email sent to {user_email}")
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Failed to send email to {user_email}: {str(e)}")
            )

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Starting rain alert checker...'))
        self.stdout.write(self.style.WARNING('This command will run indefinitely. Press Ctrl+C to stop.'))

        while True:
            try:
                # Iterate through all saved UserCity instances
                for user_city in UserCity.objects.all():
                    city_name = user_city.city
                    username = user_city.user.username
                    user_email = user_city.user.email

                    self.stdout.write(f"Checking weather for {city_name} (User: {username})...")

                    forecast_data = get_forecast_data(city_name)
                    
                    if forecast_data and 'list' in forecast_data:
                        rain_predicted = False
                        for forecast_item in forecast_data['list']:
                            if 'weather' in forecast_item and forecast_item['weather']:
                                weather_condition = forecast_item['weather'][0].get('main', '').lower()
                                if any(condition in weather_condition for condition in ['rain', 'drizzle', 'thunderstorm']):
                                    rain_predicted = True
                                    prediction_time = datetime.datetime.fromtimestamp(forecast_item['dt'])
                                    weather_description = forecast_item['weather'][0].get('description', '').capitalize()
                                    
                                    alert_msg = (
                                        f"\n{'='*60}\n"
                                        f"🌧 RAIN ALERT for {city_name} (User: {username})\n"
                                        f"Rain is predicted at {prediction_time.strftime('%Y-%m-%d %H:%M')}\n"
                                        f"Weather condition: {weather_description}\n"
                                        f"{'='*60}"
                                    )
                                    self.stdout.write(self.style.WARNING(alert_msg))
                                    
                                    # Send email alert
                                    self.send_rain_alert_email(
                                        user_email=user_email,
                                        city_name=city_name,
                                        prediction_time=prediction_time,
                                        weather_description=weather_description
                                    )
                                    break

                        if not rain_predicted:
                            self.stdout.write(f"No rain predicted for {city_name} in the near future.")
                    else:
                        self.stdout.write(
                            self.style.ERROR(f"Could not retrieve forecast data for {city_name} (User: {username}).")
                        )

                self.stdout.write(self.style.MIGRATE_HEADING("\n--- Waiting for 60 seconds before next check ---\n"))
                time.sleep(60)  # Wait for 1 minute

            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"Error occurred: {str(e)}. Retrying in 60 seconds...")
                )
                time.sleep(60) 