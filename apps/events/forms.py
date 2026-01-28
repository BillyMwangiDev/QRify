from django import forms
from .models import Event, TicketTier

class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ['title', 'start_datetime', 'end_datetime', 'location', 'capacity', 'is_published']
        widgets = {
            'start_datetime': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-input'}),
            'end_datetime': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-input'}),
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Event Title'}),
            'location': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Event Location'}),
            'capacity': forms.NumberInput(attrs={'class': 'form-input'}),
        }

class TicketTierForm(forms.ModelForm):
    class Meta:
        model = TicketTier
        fields = ['name', 'price', 'allocation']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Tier Name (e.g. VIP)'}),
            'price': forms.NumberInput(attrs={'class': 'form-input', 'step': '0.01'}),
            'allocation': forms.NumberInput(attrs={'class': 'form-input'}),
        }
