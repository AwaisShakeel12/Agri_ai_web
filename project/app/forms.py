from django import forms
from .models import UserCity

class CityForm(forms.ModelForm):
    class Meta:
        model = UserCity
        fields = ['city']