from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.generic import CreateView, UpdateView, DetailView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from .models import Event
from .forms import EventForm

class EventCreateView(LoginRequiredMixin, CreateView):
    model = Event
    form_class = EventForm
    template_name = 'events/event_form.html'
    success_url = reverse_lazy('dashboard') # Redirect to dashboard after create

    def form_valid(self, form):
        # Assign organizer based on user's organization
        # Assuming user has at least one org. 
        # In real app, we might ask which org if multiple.
        org = self.request.user.organizations.first()
        if not org:
            # Handle case where user has no org (redirect to create org?)
            # For MVP, assume org exists or auto-create?
            pass 
        form.instance.organizer = org
        return super().form_valid(form)

class EventDetailView(LoginRequiredMixin, DetailView):
    model = Event
    template_name = 'events/event_detail.html'
    context_object_name = 'event'

    def get_queryset(self):
        # Ensure user can only see their own organization's events
        return Event.objects.filter(organizer__in=self.request.user.organizations.all())

from django.views import View
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.contrib import messages
from .tasks import generate_bulk_tickets
import base64

class EventBulkUploadView(LoginRequiredMixin, View):
    def post(self, request, pk):
        event = get_object_or_404(Event, pk=pk, organizer__in=request.user.organizations.all())
        csv_file = request.FILES.get('csv_file')
        
        if not csv_file:
            messages.error(request, "No file uploaded.")
            return HttpResponseRedirect(reverse('events:detail', args=[pk]))
            
        if not csv_file.name.endswith('.csv'):
             messages.error(request, "File must be a CSV.")
             return HttpResponseRedirect(reverse('events:detail', args=[pk]))

        # Read file content
        file_data = csv_file.read().decode('utf-8')
        
        # Trigger Celery Task
        generate_bulk_tickets.delay(event.id, file_data)
        
        messages.success(request, "Bulk generation started! You will receive an email upon completion.")
        return HttpResponseRedirect(reverse('events:detail', args=[pk]))

from .services import MPesaService

class EventMPesaPayView(LoginRequiredMixin, View):
    def post(self, request, pk):
        event = get_object_or_404(Event, pk=pk)
        
        # For MVP ui, hardcoding amount or fetching from first tier
        amount = 100 
        phone = "254700000000" # Stub or get from user input
        
        try:
            response = MPesaService.initiate_stk_push(
                phone_number=phone,
                amount=amount,
                account_reference=f"Event-{event.id}",
                transaction_desc="Ticket Purchase"
            )
            messages.success(request, f"M-Pesa payment initiated! Check your phone ({phone}).")
        except Exception as e:
            messages.error(request, f"Payment failed: {str(e)}")
            
        return HttpResponseRedirect(reverse('events:detail', args=[pk]))

