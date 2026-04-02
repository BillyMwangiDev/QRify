from django import forms
from .models import Event, TicketTier


class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ['title', 'description', 'start_datetime', 'end_datetime', 'location', 'capacity', 'is_published']
        widgets = {
            'start_datetime': forms.DateTimeInput(attrs={
                'type': 'datetime-local',
                'class': 'form-input flatpickr-input',
                'data-flatpickr': 'true',
                'min': '2026-01-01T00:00',
            }),
            'end_datetime': forms.DateTimeInput(attrs={
                'type': 'datetime-local',
                'class': 'form-input flatpickr-input',
                'data-flatpickr': 'true',
                'min': '2026-01-01T00:00',
            }),
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Event Title'}),
            'description': forms.Textarea(attrs={'class': 'form-input', 'rows': 4, 'placeholder': 'Describe your event...'}),
            'location': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Event Location'}),
            'capacity': forms.NumberInput(attrs={'class': 'form-input'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get('start_datetime')
        end = cleaned_data.get('end_datetime')
        if start and end and end <= start:
            raise forms.ValidationError('End date/time must be after start date/time.')
        return cleaned_data


class TicketTierForm(forms.ModelForm):
    features_text = forms.CharField(
        required=False,
        label='Perks (comma-separated)',
        widget=forms.TextInput(attrs={
            'class': 'bg-dark-bg border border-dark-border rounded-lg px-3 py-2 text-white text-sm w-full focus:outline-none focus:ring-2 focus:ring-brand-500',
            'placeholder': 'e.g. VIP Lounge, Free Drink, Early Access',
        }),
    )

    class Meta:
        model = TicketTier
        fields = ['name', 'price', 'allocation']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'bg-dark-bg border border-dark-border rounded-lg px-3 py-2 text-white text-sm w-full focus:outline-none focus:ring-2 focus:ring-brand-500',
                'placeholder': 'e.g. VIP',
            }),
            'price': forms.NumberInput(attrs={
                'class': 'bg-dark-bg border border-dark-border rounded-lg px-3 py-2 text-white text-sm w-full focus:outline-none focus:ring-2 focus:ring-brand-500',
                'step': '0.01',
                'placeholder': '0.00',
            }),
            'allocation': forms.NumberInput(attrs={
                'class': 'bg-dark-bg border border-dark-border rounded-lg px-3 py-2 text-white text-sm w-full focus:outline-none focus:ring-2 focus:ring-brand-500',
                'placeholder': '100',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            perks = self.instance.features.get('perks', [])
            self.fields['features_text'].initial = ', '.join(perks)

    def clean_price(self):
        price = self.cleaned_data['price']
        if price <= 0:
            raise forms.ValidationError('Price must be greater than 0.')
        return price

    def clean_allocation(self):
        allocation = self.cleaned_data['allocation']
        if allocation <= 0:
            raise forms.ValidationError('Allocation must be greater than 0.')
        return allocation

    def save(self, commit=True):
        instance = super().save(commit=False)
        text = self.cleaned_data.get('features_text', '')
        perks = [s.strip() for s in text.split(',') if s.strip()]
        instance.features = {'perks': perks}
        if commit:
            instance.save()
        return instance
