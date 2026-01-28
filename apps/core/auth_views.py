from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.views import View
from apps.core.models import User

class SignupView(View):
    def get(self, request):
        if request.user.is_authenticated:
            return redirect('dashboard')
        return render(request, 'registration/signup.html')
    
    def post(self, request):
        # Get form data
        username = request.POST.get('username')
        email = request.POST.get('email')
        password1 = request.POST.get('password1')
        password2 = request.POST.get('password2')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        
        errors = {}
        
        # Validation
        if password1 != password2:
            errors['password'] = "Passwords don't match"
        
        if len(password1) < 8:
            errors['password'] = "Password must be at least 8 characters"
            
        if User.objects.filter(username=username).exists():
            errors['username'] = "Username already exists"
            
        if User.objects.filter(email=email).exists():
            errors['email'] = "Email already registered"
        
        if errors:
            return render(request, 'registration/signup.html', {'errors': errors})
        
        # Create user
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password1,
            first_name=first_name,
            last_name=last_name
        )
        
        # Log the user in
        login(request, user)
        
        return redirect('dashboard')
