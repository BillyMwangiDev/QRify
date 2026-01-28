from django.shortcuts import render
from django.http import HttpResponse
from django.contrib.auth.decorators import login_required

def index(request):
    """Landing page view"""
    return render(request, 'pages/home.html')

from django.db.models import Sum, Count, Q
from apps.events.models import Event, Ticket

@login_required
def dashboard(request):
    """Organizer dashboard view"""
    user = request.user
    
    # Get user's organization(s) - assuming single org for now or primary
    # If user can belong to multiple, we might need a selector. 
    # For MVP, assuming user.organizations.first() or all.
    
    orgs = user.organizations.all()
    events = Event.objects.filter(organizer__in=orgs).annotate(
        sold_count=Count('tickets'),  # Total tickets sold per event
        # revenue=Sum('tickets__tier__price') # Logic might be complex if tickets have no price field directly but via tier
    ).order_by('start_datetime')
    
    # Aggregates
    total_tickets_sold = Ticket.objects.filter(event__organizer__in=orgs).count()
    active_events_count = events.filter(is_published=True).count()
    
    # Calculate Revenue (Ticket -> Tier -> Price)
    # SQLite/Postgres handling of Sum with related fields can be tricky if join is deep, 
    # but straightforward in Django:
    revenue = Ticket.objects.filter(event__organizer__in=orgs).aggregate(
        total=Sum('tier__price')
    )['total'] or 0
    
    context = {
        'events': events,
        'total_tickets_sold': total_tickets_sold,
        'active_events_count': active_events_count,
        'revenue': revenue,
    }
    return render(request, 'pages/dashboard.html', context)

@login_required
def scanner(request):
    """Scanner interface view"""
    return render(request, 'pages/scan.html')

def public_qr_gen(request):
    """
    Handles public QR code generation for the landing page.
    Returns an HTML fragment with the QR image for HTMX.
    """
    data = request.GET.get('data')
    if not data:
        return HttpResponse("")
        
    import segno
    import io
    
    # Generate QR
    qr = segno.make_qr(data)
    out = io.BytesIO()
    qr.save(out, kind='png', scale=10, dark='#2ea44f', light=None) # Brand color
    out.seek(0)
    
    import base64
    b64_img = base64.b64encode(out.read()).decode('utf-8')
    
    html = f'''
    <div class="text-center animate-fade-in">
        <img src="data:image/png;base64,{b64_img}" alt="QR Code" class="mx-auto rounded-lg shadow-lg border-4 border-white/10 mb-4 mix-blend-screen" />
        <p class="text-sm text-slate-400 font-mono break-all">{data}</p>
    </div>
    '''
    
    return HttpResponse(html)
